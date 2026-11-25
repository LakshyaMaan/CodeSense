# PRODUCT DESIGN PRINCIPLES AND UI/UX STANDARDS: CODESENSE

## 1. Visual Design Philosophy: "No-AI-Slop"

CodeSense is engineered as a precision developer tool and professional programming workspace. It is strictly designed to avoid the visual tropes and clichés characteristic of generic, AI-generated website templates—commonly termed "AI Slop."

The visual direction must evoke the restraint, clarity, and authority of premium developer products (such as Linear, JetBrains IDEs, and GitHub), prioritizing dense information architecture, legibility, and functional utility over decorative excess.

---

## 2. Core Visual & Palette Direction

### 2.1 Theme & Tone
- **Overall Character:** Minimal, high-density, professional, focused, deliberate.
- **Default Visual Mode:** Dark developer workspace (deep neutral-slate background reducing eye fatigue during extended coding sessions).

### 2.2 Color System (Token Palette)

```mermaid
flowchart LR
    subgraph Base Neutrals
        BG["Deep Navy / Slate #0A0D14 (Canvas)"]
        SURF["Graphite / Charcoal #121722 (Panels)"]
        BORDER["Muted Border #1E2638 (Dividers)"]
    end
    subgraph Accent Tones
        ACC["Muted Indigo #6366F1 (Primary Focus)"]
        PURP["Restrained Violet #8B5CF6 (AI Indicators)"]
    end
    subgraph Semantic Status
        SUCC["Emerald #10B981 (Success / Passed)"]
        WARN["Amber #F59E0B (Warning / Caution)"]
        ERR["Rose #EF4444 (Error / Failed)"]
        INFO["Sky #0EA5E9 (Informational / AST)"]
    end
```

- **Canvas Background:** Deep Navy / Graphite (`#0A0D14`)
- **Panel & Card Surface:** Dark Slate Charcoal (`#121722`)
- **Container Borders & Dividers:** Subtle Slate Border (`#1E2638`)
- **Primary Accent / Brand:** Muted Indigo (`#6366F1`)
- **AI Indicator / Generative Accent:** Restrained Violet (`#8B5CF6`) — used sparingly to designate AI-synthesized content.
- **Semantic Status Indicators:**
  - *Success / Passing Tests:* Emerald (`#10B981`)
  - *Warning / Complexity Alert:* Amber (`#F59E0B`)
  - *Critical Error / Linter Failure:* Rose (`#EF4444`)
  - *Informational / Deterministic AST:* Muted Sky (`#0EA5E9`)

### 2.3 Typography Standards
- **Interface / UI Font:** Inter or Geist (`sans-serif`) — clean, geometric, high legibility at small sizes (12px–14px).
- **Code & Monospace Font:** JetBrains Mono (`monospace`) with tabular numerals and programming ligatures enabled for the Monaco editor, diff viewers, and terminal outputs.

---

## 3. Strict UI Rules ("Anti-Slop" Directives)

To maintain product integrity, future frontend development (Phase 4) must comply with these fourteen mandatory rules:

1. **Zero Emojis in the Interface:** Do not use emojis (🚀, 💡, 🔥, ✨, 🤖, etc.) anywhere in the UI, headers, cards, or status messages. Use clean, professional technical terminology.
2. **Minimal Outline Icons Only:** Avoid random decorative illustrations or heavy multi-color icons. Use consistent, lightweight outline icons (e.g., Lucide Icons) sized consistently at 14px or 16px.
3. **Restrained Color Discipline:** Colors must indicate meaning (status, syntax, or interactive state), never mere decoration. Do not use random multi-color cards.
4. **No Gratuitous Glassmorphism:** Avoid blurry frosted-glass backgrounds (`backdrop-blur-md` on everything). Use solid, high-contrast, opaque dark surfaces with clean 1px borders.
5. **No Excessive Gradients:** Avoid vibrant rainbow gradients across headers, borders, or buttons. Gradients are permitted only as subtle 1px line dividers or restrained glowing focus rings.
6. **Purposeful Card Density:** Do not wrap every single label or metric in an isolated rounded card. Group related metrics into clean tabular rows or unified data panels.
7. **Restrained Border Radii:** Avoid oversized bubbly rounded containers (`rounded-3xl`). Use tight, professional radii: `rounded-md` (4px–6px) for controls and `rounded-lg` (8px) for major panels.
8. **No Unnecessary Animations:** Avoid bouncy entry animations, floating cards, or spinning elements. UI transitions must be instantaneous or subtle micro-transitions ($\le 150\text{ms}$).
9. **Rigorous Whitespace & Grid Alignment:** Maintain strict 4px / 8px grid alignment. Prevent awkward gaps or excessive vertical padding.
10. **Typographic Hierarchy:** Differentiate information using font weight (Medium vs Regular) and subtle contrast shifts (`text-slate-200` vs `text-slate-400`), not arbitrary font size jumps.
11. **Functional Utility:** Every visual element on screen must serve an informative or actionable purpose. No decorative filler.
12. **Complete State Designs:** Every component must have explicitly designed states: *Default*, *Hover*, *Active / Focus*, *Loading Skeleton*, *Empty State*, and *Error State*.
13. **Strict Provenance Tagging:** Every panel displaying AI-generated recommendations must carry a subtle, restrained "Generative" pill, cleanly distinguishing it from deterministic static findings.
14. **Responsive Developer Layout:** Ensure the workspace accommodates side-by-side split screens comfortably on standard 1080p and 1440p displays.

---

## 4. User Experience (UX) Standards

1. **Context Preservation:** Navigating between Review, Debug, Explain, Quality, and Testing must never wipe the editor buffer or lose current analysis state.
2. **Immediate Feedback:** Interactive actions (running code, analyzing) must trigger instant visual acknowledgment ($\le 50\text{ms}$) via button state changes or progress bars.
3. **Accessible Error Locality:** Clicking any issue in the Review or Debug panels must immediately scroll the Monaco editor to the exact line number and highlight the offending token.
4. **Transparent Diffing:** Code patches must always be presented as side-by-side or inline diffs before application, allowing the user to review before accepting.
5. **Persistent Assistant Access:** The CodeSense AI Assistant must be accessible as a non-intrusive collapsible drawer or sidebar, maintaining continuous awareness of editor changes without obscuring code.

*Note: In accordance with Phase 1 constraints, these standards define the design system specifications to be implemented during Phase 4 (Frontend Development). No CSS or UI templates are implemented in Phase 1.*
