---
name: ui-design-system
description: >-
  Builds, audits, and maintains scalable UI design systems, token architectures,
  modern responsive styling, micro-animations, glassmorphism, and accessible components.
  Use when designing new UI components, updating CSS styles, creating design tokens,
  or standardizing interface aesthetics.
---

# UI Design System

A structured guide for creating high-end, modern web interfaces with consistent tokens, fluid typography, rich aesthetics, and accessible interactive patterns.

## Core Aesthetic Principles

1.  **Rich Visual Depth**:
    *   Sleek dark modes with curated dark tones (`#0a0b10`, `#121520`, `#1a1d2e`), avoiding harsh pure black `#000000`.
    *   Subtle multi-layered shadows and smooth glow effects (`box-shadow: 0 8px 32px rgba(0, 0, 0, 0.37)`).
    *   Glassmorphism: `backdrop-filter: blur(12px); background: rgba(255, 255, 255, 0.05); border: 1px solid rgba(255, 255, 255, 0.1);`.

2.  **Typography**:
    *   Use modern sans-serif fonts (`Inter`, `Outfit`, `Plus Jakarta Sans`, `system-ui`).
    *   Establish clear typographic scale: Display (32-40px), Heading 1 (24-28px), Heading 2 (18-20px), Body (14-16px), Caption (12-13px).

3.  **Color Tokens**:
    *   Accent / Primary: Vibrant neon or saturated cyan/violet (e.g., `#6366f1`, `#8b5cf6`, `#38bdf8`).
    *   Surface / Cards: `#1e2238`, `#16192b`.
    *   Text: Primary (`#f8fafc`), Secondary (`#94a3b8`), Muted (`#64748b`).

4.  **Micro-Interactions & Animation**:
    *   Transitions: `transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);`.
    *   Interactive states: Elevate cards on hover (`transform: translateY(-2px); border-color: rgba(99, 102, 241, 0.4);`).
    *   Active button feedback: `transform: scale(0.98);`.

## Component Checklist

When building or updating UI components:
*   [ ] Verify color contrast meets WCAG AA (at least 4.5:1 for normal text).
*   [ ] Test responsive layout across mobile, tablet, and ultra-wide screens.
*   [ ] Ensure every interactive element has accessible `:hover`, `:focus-visible`, and `:active` states.
*   [ ] Avoid hardcoded magic numbers; use CSS custom variables (`var(--color-primary)`, `var(--radius-md)`).
