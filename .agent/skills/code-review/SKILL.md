---
name: code-review
description: >-
  Performs rigorous code reviews focusing on logic correctness, security vulnerabilities,
  performance bottlenecks, error resilience, and maintainability across Python,
  JavaScript, and CSS. Use when the user requests a code review, PR check, or audit
  of recent changes.
---

# Code Review

A systematic, actionable approach to reviewing code changes to ensure production readiness, security, and performance.

## Review Pillars

### 1. Correctness & Edge Cases
*   Are null, undefined, or empty collections handled gracefully?
*   Are async functions properly awaited and error-handled (`try...catch`, `try...except`)?
*   Are race conditions possible in concurrent operations or event listeners?
*   Are file paths normalized for cross-platform compatibility (especially Windows vs Linux)?

### 2. Security
*   **Input Sanitization**: Are query parameters, route inputs, and file uploads validated?
*   **Path Traversal**: Are paths constrained to allowed directories (e.g., preventing `../` traversal in manga file serving)?
*   **Command Injection**: Avoid `shell=True` in subprocesses without strict validation.
*   **XSS**: Ensure HTML templates do not render unescaped user or scraped inputs.

### 3. Performance
*   **I/O Bottlenecks**: Are disk reads/writes cached where appropriate (e.g., OCR results, generated TTS clips)?
*   **Memory Footprint**: Are large image buffers or audio streams released or cleaned up?
*   **DOM Updates**: Are DOM modifications batched rather than triggering repeated reflows?

### 4. Code Quality & Standards
*   **Naming**: Meaningful, self-documenting variable and function names.
*   **Modularity**: Functions should do one thing well; avoid 500+ line monolithic functions.
*   **Typing**: Leverage Python type hints and structured models (`Pydantic`).

## Output Format

When providing code review feedback, structure findings as:
1.  **Summary**: High-level verdict (Ready to merge / Needs revision).
2.  **Critical Issues (P0/P1)**: Bugs, memory leaks, or security vulnerabilities that must be fixed.
3.  **Improvements (P2/P3)**: Performance optimizations, code styling, or refactoring opportunities.
4.  **Positive Highlights**: Commend well-designed patterns or clean logic.
