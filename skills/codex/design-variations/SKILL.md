---
name: design-variations
description: Explore app screens or flows with the user through five interactive design variations per screen in Codex. Use for requests to compare UI directions, design a mobile or desktop version with variations, or work through an artboard. Skip small UI tweaks and implementation of an already chosen design.
---

# Design Variations

Work one screen at a time. Let the user try alternatives, combine details and approve the result before moving on. Keep app code unchanged until the user asks for implementation.

## Set the direction

Use the product context and references the user supplied. For an existing app, ground the session in its screens, navigation, data shapes, tokens, fonts and components. If the user asks to adapt a codebase, inspect it for that context before starting the mockups. Use realistic sample values and local interactions.

For a platform change, map the existing screens to the target platform and propose an order. Start with the shell or home screen so subsequent screens inherit the approved navigation. Establish the target viewport, such as 390×844 for mobile.

## Compare and refine

1. Use the Codex `visualize` skill and read its `mockups.md` guide. Keep one editable inline HTML fragment per screen. Follow the skill's file and response rules, including the visualization reference in the final response on every turn that creates or updates a preview.
2. Build five complete designs unless the user requests a different count. Include a familiar layout and a bold departure. Vary information hierarchy, navigation, density and interaction while keeping the example data consistent.
3. Use the native `.viz-carousel` with stable, descriptive `data-variant` names such as **Timeline** and **Split view**. Give each design a one-line caption outside the product UI with its A–E shorthand and distinguishing feature. Keep letters out of the picker names. Show designs side by side when the user asks for simultaneous comparison.
4. Make the decisions testable. Let the user open the sheet, switch tabs or expand a row when that behavior matters. Use the host's optional `Tweak` controls for useful adjustments. Check that controls work and content fits at the target size and at narrow widths.
5. Ask one short question, such as “Which layout should we keep, and what would you borrow from the others?” Accept names or letters. Carousel navigation alone never indicates approval. Answer comparisons briefly using visible differences.
6. Apply feedback literally. For “A with C’s chart and B’s detail sheet,” insert **Chosen** as the first variant in the same fragment. The carousel always opens on its first child. Preserve the originals and their labels. Update **Chosen** in place on later rounds and show only the changed screen.
7. On approval, including “next screen,” record the choice and advance without another confirmation. For a straight pick, the selected original is the approved design. Carry forward approved details, including any submitted control changes.

## Decision log and handoff

Keep a running decision log in the conversation and lead the final recap with it. Record each screen, viewport, chosen name or combination, behavior, states, data sources and new backend requirements. Preserve enough detail to reproduce the result without relying on transient preview state.

When the user requests tickets, file one per screen and separate tickets for shared components, the shell and backend work. Mark the shell as blocking dependent screens. Include the relevant decisions and a screenshot of the approved design at the target viewport.

For a clean screenshot, preview the fragment with Visualize's `scripts/render.py`. Inside the preview iframe, select the approved variant by name, reproduce the agreed interaction state and capture just the product surface. Exclude the caption and carousel controls.

Link a shared design only when a real, accessible URL exists. Keep local fragment paths out of tickets. Export or publish only on request. If capture or attachment is unavailable, flag the missing screenshot and include the reproducible design details.

Require the rendered screen to match the approved reference at the same viewport except for deviations named in the ticket. When implementation is requested, compare both renders and include both screenshots on the implementation PR. Use `$spawn-orchestrator` when the user requests parallel backlog execution.
