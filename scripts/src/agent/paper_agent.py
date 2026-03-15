"""Main paper agent orchestrator."""

import base64
import re
from pathlib import Path
from typing import Optional

import requests
from loguru import logger

from ..analysis import CitationTracker, ResultExtractor
from ..llm import LLMClient, Message
from ..output import MarkdownGenerator, PaperSummary
from ..parsers import PDFParser, UniversalParser
from ..prompts import (
    FINAL_SUMMARY_PROMPT,
    INNOVATION_PROMPT,
    PAPER_INTRO_PROMPT,
    PROJECT_CONTEXT_PROMPT,
    RESULTS_PROMPT,
    SYSTEM_PROMPT,
    TECHNIQUE_PROMPT,
    TITLE_AUTHORS_EXTRACT_PROMPT,
)
from ..config import settings


class PaperAgent:
    """Main agent for paper reading and summarization."""

    def __init__(
        self,
        model: Optional[str] = None,
        temperature: float = 0.7,
    ):
        self.llm = LLMClient(model=model, temperature=temperature)
        self.markdown_gen = MarkdownGenerator()
        self.citation_tracker = CitationTracker()
        self.result_extractor = ResultExtractor()

    def read_and_summarize(
        self,
        paper_path: str | Path,
        output_path: Optional[Path] = None,
    ) -> PaperSummary:
        """Read a paper (PDF or HTML) and generate summary."""
        paper_path = Path(paper_path)

        logger.info(f"Starting paper analysis: {paper_path.name}")

        # Determine file type and parse accordingly
        suffix = paper_path.suffix.lower()

        if suffix in [".html", ".htm"]:
            # Parse HTML
            logger.info("Step 1: Parsing HTML...")
            parser = UniversalParser()
            parsed = parser.parse(paper_path)

            title = parsed.title if parsed.title != "Untitled" else paper_path.stem
            authors = parsed.metadata.get("author", "Unknown")
            full_text = parsed.text
        else:
            # Parse PDF (default)
            logger.info("Step 1: Parsing PDF...")
            parser = PDFParser(paper_path)
            doc = parser.parse()

            # Extract metadata - fallback to parsing first page if PDF metadata is empty
            title = doc.metadata.title if doc.metadata and doc.metadata.title != "Unknown Title" else paper_path.stem
            authors = doc.metadata.author if doc.metadata and doc.metadata.author != "Unknown Author" else "Unknown"

            # If authors still unknown, try to extract from first page using LLM
            if authors == "Unknown" and doc.pages:
                first_page_text = doc.pages[0].text[:2000]  # Increase text for more context
                title, authors = self._extract_title_authors_with_llm(
                    first_page_text, title, paper_path.stem
                )

            # Extract full text
            full_text = parser.get_full_text()

        # Step 3: Extract citations and results (pre-analysis)
        logger.info("Step 2: Extracting citations and results...")
        self.citation_tracker.extract_citations(full_text)
        self.result_extractor.extract_results(full_text)

        # Step 4: Extract GitHub URLs and fetch project context
        project_context = ""
        github_urls = self._extract_github_urls(full_text)
        if github_urls:
            logger.info(f"Found GitHub URLs: {github_urls}")
            project_context = self._fetch_project_context(github_urls)
            if project_context:
                logger.info("Fetched project context from GitHub")

        # Step 5: Generate structured summary via LLM
        logger.info("Step 3: Generating summary via LLM...")

        # For long papers, we may need to chunk
        if len(full_text) > 50000:
            logger.info("Paper is long, using chunked approach...")
            summary = self._summarize_long_paper(title, authors, full_text, project_context)
        else:
            summary = self._summarize_paper(title, authors, full_text, project_context)

        # Set metadata
        summary.source_file = str(paper_path)

        # Step 5: Save to file if output path provided
        if output_path:
            output_path = Path(output_path)
            logger.info(f"Step 4: Saving to {output_path}")
            if not output_path.suffix:
                output_path = output_path / f"{paper_path.stem}_summary.md"
            self.markdown_gen.save(summary, output_path)

        logger.info(f"Summary generated: {title}")
        return summary

    def _summarize_paper(
        self,
        title: str,
        authors: str,
        content: str,
        project_context: str = "",
    ) -> PaperSummary:
        """Summarize a standard-length paper."""
        # Build the prompt with all content
        if project_context:
            prompt_content = self._build_prompt_with_project_context(
                title, authors, content, project_context
            )
        else:
            prompt_content = f"""## 论文信息
标题: {title}
作者: {authors}

## 论文内容
{content}

请根据以上内容，生成完整的论文总结。"""

        # Call LLM with final summary prompt
        response = self.llm.complete(
            messages=[Message(role="user", content=prompt_content)],
            system_prompt=SYSTEM_PROMPT if not project_context else SYSTEM_PROMPT + "\n\n" + PROJECT_CONTEXT_PROMPT,
        )

        # Parse the structured response
        return self._parse_llm_response(response.content, title, authors)

    def _summarize_long_paper(
        self,
        title: str,
        authors: str,
        content: str,
        project_context: str = "",
    ) -> PaperSummary:
        """Summarize a long paper by chunking."""
        # Split into chunks
        max_chars = 40000
        chunks = []
        for i in range(0, len(content), max_chars):
            chunks.append(content[i : i + max_chars])

        logger.info(f"Processing {len(chunks)} chunks...")

        # Process each chunk for different aspects
        introduction = ""
        innovations = []
        technique = ""
        results = ""

        system_prompt = SYSTEM_PROMPT
        if project_context:
            system_prompt = SYSTEM_PROMPT + "\n\n" + PROJECT_CONTEXT_PROMPT

        for i, chunk in enumerate(chunks[:3]):  # Limit to first 3 chunks for speed
            logger.info(f"Processing chunk {i + 1}/{len(chunks[:3])}...")

            # Introduction from first chunk
            if i == 0:
                response = self.llm.complete(
                    messages=[Message(role="user", content=PAPER_INTRO_PROMPT + "\n\n" + chunk)],
                    system_prompt=system_prompt,
                )
                introduction = response.content

            # Innovations from first two chunks
            if i < 2:
                response = self.llm.complete(
                    messages=[Message(role="user", content=INNOVATION_PROMPT + "\n\n" + chunk)],
                    system_prompt=system_prompt,
                )
                innovations.append(response.content)

            # Technique from any chunk
            response = self.llm.complete(
                messages=[Message(role="user", content=TECHNIQUE_PROMPT + "\n\n" + chunk)],
                system_prompt=system_prompt,
            )
            if not technique:
                technique = response.content

            # Results from later chunks
            if i >= 1:
                response = self.llm.complete(
                    messages=[Message(role="user", content=RESULTS_PROMPT + "\n\n" + chunk)],
                    system_prompt=SYSTEM_PROMPT,
                )
                if not results:
                    results = response.content

        # Generate final summary
        final_content = f"""
## 论文信息
标题: {title}
作者: {authors}

## 论文简介
{introduction}

## 论文创新点
{chr(10).join(innovations)}

## 核心技术
{technique}

## 实验结果
{results}
"""

        response = self.llm.complete(
            messages=[Message(role="user", content=FINAL_SUMMARY_PROMPT.format(
                title=title,
                authors=authors,
                content=final_content,
            ))],
            system_prompt=SYSTEM_PROMPT,
        )

        return self._parse_llm_response(response.content, title, authors)

    def _parse_llm_response(self, content: str, title: str, authors: str) -> PaperSummary:
        """Parse LLM response into structured summary."""
        summary = PaperSummary(
            title=title,
            authors=authors,
        )

        # Initialize section tracking
        sections = {
            "abstract": [],
            "introduction": [],
            "innovations": [],
            "technique": [],
            "method_details": [],
            "experiments": [],
            "results": [],
            "discussion": [],
            "conclusion": [],
            "limitations": [],
            "future_work": [],
        }
        current_section = None
        section_content = []

        lines = content.split("\n")

        for line in lines:
            line = line.strip()
            if not line:
                continue

            # Detect section headers (check for markdown headers ## or ###)
            section_key = self._detect_section(line)
            if section_key:
                # Save previous section content
                if current_section and section_content:
                    sections[current_section].extend(section_content)
                # Start new section
                current_section = section_key
                section_content = []
                # Remove the header line from content
                continue

            # Add content to current section
            if current_section:
                section_content.append(line)
            else:
                # If no section detected yet, collect content
                section_content.append(line)

        # Save last section
        if current_section and section_content:
            sections[current_section].extend(section_content)

        # Assign to summary fields
        summary.abstract = "\n".join(sections["abstract"])
        summary.introduction = "\n".join(sections["introduction"])

        # Parse innovations - could be list items or paragraphs
        if sections["innovations"]:
            summary.innovations = self._parse_innovations(sections["innovations"])

        summary.technique = "\n".join(sections["technique"])
        summary.method_details = "\n".join(sections["method_details"])
        summary.experiments = "\n".join(sections["experiments"])
        summary.results = "\n".join(sections["results"])
        summary.discussion = "\n".join(sections["discussion"])
        summary.conclusion = "\n".join(sections["conclusion"])
        summary.limitations = "\n".join(sections["limitations"])
        summary.future_work = "\n".join(sections["future_work"])

        # Fallback: if results is empty but we have unassigned content
        if not summary.results and sections["abstract"]:
            # Try to use abstract as results fallback
            pass

        return summary

    def _detect_section(self, line: str) -> Optional[str]:
        """Detect section type from header line."""
        # Remove markdown headers (# ## ###)
        clean_line = line.lstrip("#").strip().lower()

        # Abstract section
        if "摘要" in clean_line or "abstract" in clean_line:
            return "abstract"

        # Introduction section
        if "简介" in clean_line or "引言" in clean_line or "introduction" in clean_line:
            return "introduction"

        # Innovation section
        if "创新" in clean_line or "contribution" in clean_line or "innovation" in clean_line:
            return "innovations"

        # Technique/Method section
        if "技术" in clean_line or "方法" in clean_line or "technique" in clean_line or "method" in clean_line:
            return "technique"

        # Method details
        if "细节" in clean_line or "details" in clean_line or "实现" in clean_line:
            return "method_details"

        # Experiments
        if "实验" in clean_line or "experiment" in clean_line:
            return "experiments"

        # Results
        if "结果" in clean_line or "result" in clean_line:
            return "results"

        # Discussion
        if "讨论" in clean_line or "discussion" in clean_line:
            return "discussion"

        # Conclusion
        if "结论" in clean_line or "conclusion" in clean_line:
            return "conclusion"

        # Limitations
        if "局限" in clean_line or "limitation" in clean_line:
            return "limitations"

        # Future work
        if "未来" in clean_line or "future" in clean_line:
            return "future_work"

        return None

    def _parse_innovations(self, content: list[str]) -> list[str]:
        """Parse innovation content into structured list."""
        innovations = []
        current_innovation = []

        for line in content:
            # Check for numbered items (1. 2. 3. or - )
            if line and (line[0].isdigit() or line.startswith("-") or line.startswith("*")):
                if current_innovation:
                    innovations.append("\n".join(current_innovation))
                    current_innovation = []
            current_innovation.append(line)

        if current_innovation:
            innovations.append("\n".join(current_innovation))

        return innovations if innovations else ["\n".join(content)]

    def _extract_title_authors_from_text(
        self, text: str, current_title: str, fallback_title: str
    ) -> tuple[str, str]:
        """Extract title and authors from first page text.

        Args:
            text: First page text content
            current_title: Current title from PDF metadata or filename
            fallback_title: Fallback title from filename

        Returns:
            Tuple of (title, authors)
        """
        import re

        lines = text.split("\n")
        title = current_title
        authors = "Unknown"

        # Patterns to exclude from title
        exclude_patterns = [
            r"^abstract$",
            r"^introduction$",
            r"^\d+$",
            r"^chapter\s+\d+",
            r"^section\s+\d+",
        ]

        # Patterns that indicate authors line
        author_indicators = [
            "university", "institute", "college", "school", "department",
            "lab", "laboratory", "research", "@", "email", "tech",
        ]

        # Find title: usually the first non-empty line that's not too short
        title_candidates = []
        for line in lines[:20]:
            line = line.strip()
            if not line:
                continue
            # Skip if too short or matches exclude patterns
            if len(line) < 15:
                continue
            if any(re.match(p, line.lower()) for p in exclude_patterns):
                continue
            # Title should not contain typical author indicators
            if any(ind in line.lower() for ind in author_indicators):
                continue
            title_candidates.append(line)
            if len(title_candidates) >= 3:
                break

        # Use first significant line as title if current title is just filename
        if title == fallback_title and title_candidates:
            # Check if the candidate looks like a good title
            first_candidate = title_candidates[0]
            # Good titles are usually longer and don't end with typical author affiliations
            if len(first_candidate) > 20 and not any(ind in first_candidate.lower() for ind in author_indicators):
                title = first_candidate

        # Find authors: look for lines after title that contain author indicators
        in_author_section = False
        author_lines = []

        for i, line in enumerate(lines):
            line = line.strip()
            if not line:
                in_author_section = False
                continue

            # If we found title candidates, start looking for authors after them
            if title_candidates and any(line == tc for tc in title_candidates[:2]):
                in_author_section = True
                continue

            if in_author_section:
                # Check if this line looks like authors
                if len(line) > 10 and len(line) < 200:
                    # Check for author indicators
                    if any(ind in line.lower() for ind in author_indicators) or "," in line or "&" in line:
                        author_lines.append(line)
                    elif len(author_lines) > 0 and line[0].isupper():
                        # Could be continuation of authors
                        author_lines.append(line)
                    elif author_lines:
                        # Probably moved to next section
                        break

        if author_lines:
            authors = " ".join(author_lines[:2])  # Take first 2 lines max

        return title, authors

    def _extract_title_authors_with_llm(
        self, text: str, current_title: str, fallback_title: str
    ) -> tuple[str, str]:
        """Extract title and authors using LLM.

        Args:
            text: First page text content
            current_title: Current title from PDF metadata
            fallback_title: Fallback title from filename

        Returns:
            Tuple of (title, authors)
        """
        import json

        # Build prompt
        prompt = TITLE_AUTHORS_EXTRACT_PROMPT.format(first_page_text=text[:3000])

        try:
            response = self.llm.complete(
                messages=[Message(role="user", content=prompt)],
                system_prompt="你是一个学术论文信息提取助手。请准确提取论文的标题和作者信息。",
            )

            # Parse JSON response
            content = response.content.strip()
            # Handle possible markdown code blocks
            if content.startswith("```"):
                content = content.split("```")[1]
                if content.startswith("json"):
                    content = content[4:]
            if content.endswith("```"):
                content = content[:-3]

            data = json.loads(content.strip())

            title = data.get("title") or current_title or fallback_title
            authors = data.get("authors") or "Unknown"

            logger.info(f"LLM extracted title: {title[:50]}..., authors: {authors[:50]}...")

            return title, authors

        except Exception as e:
            logger.warning(f"LLM extraction failed: {e}, falling back to regex method")
            # Fallback to original method on failure
            return self._extract_title_authors_from_text(text, current_title, fallback_title)

    def _extract_github_urls(self, text: str) -> list[str]:
        """Extract GitHub repository URLs from text.

        Args:
            text: Text content to search for GitHub URLs

        Returns:
            List of GitHub repository URLs
        """
        # Patterns for GitHub URLs
        patterns = [
            r'https?://github\.com/[\w\-]+/[\w\-.]+',
            r'github\.com/[\w\-]+/[\w\-.]+',
            r'git@github\.com:[\w\-]+/[\w\-.]+\.git',
        ]

        urls = []
        for pattern in patterns:
            matches = re.findall(pattern, text)
            urls.extend(matches)

        # Remove duplicates while preserving order
        seen = set()
        unique_urls = []
        for url in urls:
            # Clean up URL (remove trailing .git, etc.)
            clean_url = url.rstrip('/').rstrip('.git')
            if clean_url not in seen:
                seen.add(clean_url)
                unique_urls.append(clean_url)

        return unique_urls

    def _fetch_github_readme(self, owner: str, repo: str) -> str:
        """Fetch README content from GitHub repository.

        Args:
            owner: Repository owner
            repo: Repository name

        Returns:
            README content as string, empty string if not found
        """
        try:
            # Try to get README with common names
            readme_names = ["README.md", "README.rst", "README.txt", "README"]

            for name in readme_names:
                url = f"https://api.github.com/repos/{owner}/{repo}/contents/{name}"
                response = requests.get(url, timeout=10)

                if response.status_code == 200:
                    data = response.json()
                    if "content" in data:
                        # Decode base64 content
                        content = base64.b64decode(data["content"]).decode("utf-8")
                        logger.info(f"Fetched README ({name}) from {owner}/{repo}")
                        return content[:5000]  # Limit to 5000 chars

            logger.info(f"No README found for {owner}/{repo}")
            return ""

        except Exception as e:
            logger.warning(f"Failed to fetch README from {owner}/{repo}: {e}")
            return ""

    def _fetch_github_file(self, owner: str, repo: str, file_path: str) -> str:
        """Fetch a specific file from GitHub repository.

        Args:
            owner: Repository owner
            repo: Repository name
            file_path: Path to the file

        Returns:
            File content as string, empty string if not found
        """
        try:
            url = f"https://api.github.com/repos/{owner}/{repo}/contents/{file_path}"
            response = requests.get(url, timeout=10)

            if response.status_code == 200:
                data = response.json()
                if "content" in data:
                    content = base64.b64decode(data["content"]).decode("utf-8")
                    logger.info(f"Fetched file {file_path} from {owner}/{repo}")
                    return content[:3000]  # Limit to 3000 chars

            return ""

        except Exception as e:
            logger.warning(f"Failed to fetch file {file_path} from {owner}/{repo}: {e}")
            return ""

    def _list_repo_files(self, owner: str, repo: str) -> list[str]:
        """List files in repository root.

        Args:
            owner: Repository owner
            repo: Repository name

        Returns:
            List of file paths in repository
        """
        try:
            url = f"https://api.github.com/repos/{owner}/{repo}/contents/"
            response = requests.get(url, timeout=10)

            if response.status_code == 200:
                files = response.json()
                return [f["path"] for f in files if f.get("type") == "file"]

            return []

        except Exception as e:
            logger.warning(f"Failed to list files from {owner}/{repo}: {e}")
            return []

    def _extract_key_code_files(self, file_list: list[str]) -> list[str]:
        """Extract key code files from repository file list.

        Args:
            file_list: List of file paths in repository

        Returns:
            List of key code files to include in summary
        """
        # Priority patterns for important files
        priority_patterns = [
            r'\.py$',
            r'\.js$',
            r'\.ts$',
            r'\.cpp$',
            r'\.c$',
            r'\.java$',
            r'model\.',
            r'train\.',
            r'engine\.',
            r'core\.',
            r'config\.',
        ]

        key_files = []

        for file_path in file_list:
            # Skip test files, docs, etc.
            if any(x in file_path.lower() for x in ["test", "doc", "example", "demo"]):
                continue
            if not any(re.search(p, file_path) for p in priority_patterns):
                continue
            key_files.append(file_path)

        return key_files[:5]  # Limit to 5 key files

    def _build_prompt_with_project_context(
        self,
        title: str,
        authors: str,
        content: str,
        project_context: str,
    ) -> str:
        """Build prompt with project context for LLM.

        Args:
            title: Paper title
            authors: Paper authors
            content: Paper content
            project_context: Project file context

        Returns:
            Formatted prompt string
        """
        return f"""## 论文信息
标题: {title}
作者: {authors}

## 论文内容
{content}

## 项目代码上下文
{project_context}

请根据以上内容，生成完整的论文总结。

**重要要求**：在"核心技术"或"方法细节"部分，你必须主动引用上面的项目代码来解释论文中的核心算法和实现细节。
1. 保持专业的学术语言
2. 代码示例应简洁明了，每段不超过5行
3. 使用```代码块格式，并在代码后简要解释其含义
4. 只引用最关键的代码片段，不要过度引用"""

    def _fetch_project_context(self, github_urls: list[str]) -> str:
        """Fetch project context from GitHub repositories.

        Args:
            github_urls: List of GitHub repository URLs

        Returns:
            Formatted project context string
        """
        if not github_urls:
            return ""

        context_parts = []

        for url in github_urls[:2]:  # Limit to 2 repos
            # Extract owner and repo from URL
            match = re.search(r'github\.com/([\w\-]+)/([\w\-.]+)', url)
            if not match:
                continue

            owner, repo = match.groups()
            repo = repo.rstrip('/').rstrip('.git')

            # Get README
            readme = self._fetch_github_readme(owner, repo)
            if readme:
                context_parts.append(f"### 仓库: {owner}/{repo}\n\n**README:**\n{readme[:2000]}")

            # Get key source files
            files = self._list_repo_files(owner, repo)
            key_files = self._extract_key_code_files(files)

            for file_path in key_files[:3]:
                content = self._fetch_github_file(owner, repo, file_path)
                if content:
                    context_parts.append(f"\n**文件: {file_path}**\n```\n{content[:800]}\n```")

        if context_parts:
            return "\n\n".join(context_parts)
        return ""
