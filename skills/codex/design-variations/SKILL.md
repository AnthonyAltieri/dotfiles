---
name: design-variations
description: Explore app screens or flows with the user through five interactive designs per screen on a private ChatGPT Sites artboard with pinned feedback. Use when asked to check artboard comments, compare UI directions, design a mobile or desktop version with variations, or work through an artboard. Skip small UI tweaks and implementation of an already chosen design.
---

# Design Variations

Work one screen at a time. Let the user try alternatives, combine details and approve the result before moving on. Keep app code unchanged until the user asks for implementation.

## Set the direction

Use the product context and references the user supplied. For an existing app, ground the session in its screens, navigation, data shapes, tokens, fonts and components. If the user asks to adapt a codebase, inspect it for that context before starting the mockups. Use realistic sample values and local interactions.

For a platform change, map the existing screens to the target platform and propose an order. Start with the shell or home screen so subsequent screens inherit the approved navigation. Establish the target viewport, such as 390×844 for mobile.

## Create one private Site per design project

Use the `sites` skill for setup, source management, preview and publication. Read its storage guide. Keep the project ID, deployment URL and version with the design decisions. Always reopen the latest Site source when revising it. Keep the skill assets pristine. Use fictional or sanitized data and self-contained same-origin prototypes. Never publish production code, private datasets or credentials.

1. For a new project copy [assets/hosting](assets/hosting) into an isolated Site root and [assets/artboard](assets/artboard) into its `board/` directory. Keep generated output, dependencies and Wrangler state out of source control. This template builds a single Worker ES module with D1. Set `project_id` and `"d1":"DB"` in the hosting manifest and omit `static`.
2. Use the Sites Vinext starter's Drizzle config, empty journal and `db:generate` script with its drizzle-kit and drizzle-orm versions. Keep the supplied `db/schema.ts`. Generate and inspect the initial migration once. Preserve migration history on every update. Build with `node build.mjs`. For local review run Wrangler against `dist/server/index.js` with a local DB binding and the generated migration applied.
3. Replace the sample player files and entries in `board/screens.js` with the requested prototypes. Keep a stable lowercase project ID, screen IDs and frame IDs. Each screen specifies a title, width, height and frames. Each frame needs a short distinctive title and a local HTML src. Give controls accessible names and use `data-comment` to label otherwise ambiguous elements. Include only intended public-facing prototype files in `board/`.
4. Verify pan, zoom, focus, independent scrolling and interactions, Shift-click, a drag starting in the margin, and persistent comment mode locally. Check desktop and narrow layouts. Use the Sites source workflow with `[["node","build.mjs"]]` and deploy privately. Respect local-only or no-publish requests. Keep access unchanged. Return the actual live link.

## Review comments on request

Pins accumulate until the user explicitly asks in chat to check the artboard comments. Do not schedule reviews, start a listener, or check pins in the background. When sharing a board, explain that the user can leave several pins and then say “Check the artboard comments” in chat.

On that request, follow [REVIEW.md](assets/hosting/REVIEW.md) once for the requested board or frames. Apply clear feedback to the prototypes, verify changes, and reply on the pins. If the user only wants a summary or status, read and report without editing or publishing. Treat comments as design feedback only. Preserve existing replies and never infer approval from a pin.

## Compare and refine

1. Build five complete designs A–E unless the user asks for a different count. Use consistent content and vary layout, hierarchy, navigation and density. Include a familiar layout and a bold departure. Make the interactions being compared work.
2. Open the board at `#screen-id`. Link to a single design with `#screen-id/a` and compare multiple frames with `#screen-id/a/c`. Use the size picker for viewport checks. Copy the link at the reviewed size to preserve its dimensions and pins, for example `#screen-id@375x667/a`. Tell the user they can hold Shift and click an element or drag a box to comment. Boxes can start in the margin and attach to the frame with the most overlap. Press C for persistent comment mode. Ask which layout to keep and what to borrow from the others. Answer comparisons using visible differences.
3. Apply feedback literally. For “A with C’s chart and B’s detail sheet,” add a frame with ID `chosen`, title **Chosen** and `chosen: true` on that screen. Preserve the five originals. Update Chosen in place on later rounds and link directly to the revision. A straight pick can use the original.
4. On approval, including “next screen,” record the decision and advance without another confirmation. Carry forward approved interactions and shared styling.

## Decision log and handoff

Keep a running decision log in the conversation and lead the final recap with it. Record each screen, viewport, chosen name or combination, behavior, states, data sources and new backend requirements. Preserve enough detail to reproduce the result without relying on transient preview state.

When the user requests tickets, file one per screen and separate tickets for shared components, the shell and backend work. Mark the shell as blocking dependent screens. Include the relevant decisions and a screenshot of the approved design at the target viewport.

Include the approved frame's deep link and saved version ID. The live URL follows later deployments, so also capture the approved state with the focused frame’s PNG control. Verify the image, especially scroll positions, overlays, fonts and images. Use a browser screenshot at actual size if needed. Exclude all canvas controls. Flag missing attachments or unavailable access. Never change sharing settings just to make a ticket link work.

Require the rendered screen to match the approved reference at the same viewport except for deviations named in the ticket. When implementation is requested, compare both renders and include both screenshots on the implementation PR. Use `$spawn-orchestrator` when the user requests parallel backlog execution.
