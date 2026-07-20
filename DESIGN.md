---
name: NIVA
description: Green-white local AI assistant for desktop, browser, tools, memory, and multi-model AI.
colors:
  command-bg: "#f5fbf7"
  shell-bg: "#ffffff"
  panel-bg: "#ffffff"
  composer-bg: "#f8fff9"
  hover-bg: "#e7f8ee"
  ink: "#0b2f21"
  body-text: "#173b2b"
  muted-text: "#547466"
  quiet-text: "#739285"
  action-surface: "#17834f"
  action-ink: "#ffffff"
  intelligent-green: "#17834f"
  focus-green: "#1f9a5f"
  success: "#17834f"
  danger: "#873b3a"
  soft-mint: "#dcfce7"
typography:
  display:
    fontFamily: "Georgia, Times New Roman, serif"
    fontSize: "46px"
    fontWeight: 500
    lineHeight: 1.05
    letterSpacing: "0"
  headline:
    fontFamily: "Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
    fontSize: "24px"
    fontWeight: 800
    lineHeight: 1.2
    letterSpacing: "0"
  title:
    fontFamily: "Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
    fontSize: "18px"
    fontWeight: 760
    lineHeight: 1.3
    letterSpacing: "0"
  body:
    fontFamily: "Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.48
    letterSpacing: "0"
  label:
    fontFamily: "Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
    fontSize: "12px"
    fontWeight: 760
    lineHeight: 1.2
    letterSpacing: "0"
rounded:
  control: "7px"
  compact: "8px"
  panel: "10px"
  modal: "12px"
  preview: "14px"
  composer: "22px"
  pill: "999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "14px"
  lg: "16px"
  xl: "24px"
  shell: "28px"
components:
  button-primary:
    backgroundColor: "{colors.action-surface}"
    textColor: "{colors.action-ink}"
    rounded: "{rounded.control}"
    padding: "0 16px"
    height: "42px"
  button-ghost:
    backgroundColor: "{colors.panel-bg}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: "0 12px"
    height: "34px"
  input-command:
    backgroundColor: "{colors.composer-bg}"
    textColor: "{colors.ink}"
    rounded: "{rounded.composer}"
    padding: "16px"
  sidebar-nav-active:
    backgroundColor: "{colors.panel-bg}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: "0 8px"
    height: "33px"
  status-chip:
    backgroundColor: "{colors.panel-bg}"
    textColor: "{colors.body-text}"
    rounded: "{rounded.compact}"
    padding: "0 13px"
    height: "42px"
---

# Design System: NIVA

## 1. Overview

**Creative North Star: "The Living Command Workspace"**

NIVA is the named assistant inside AI-OS: a local command surface for real machine control. The visual system should feel intelligent, clean, composed, and operational: bright enough for daily use, precise enough for tools and debugging, and explicit enough that the user always understands what the AI can see, plan, approve, and execute.

The current interface has two layers: a green-white entry/auth surface and an authenticated command console. The command console is the product truth. Landing, signup, dashboard, and browser extension should share the same NIVA mark, green action language, white surfaces, and mint support states.

It explicitly rejects the PRODUCT.md anti-references: generic SaaS dashboard, decorative landing-page template, normal chatbot with a few extra buttons, noisy gradients, over-rounded card piles, excessive beige or gold decoration, and anything that feels like a marketing mock instead of a working local control room.

**Key Characteristics:**

- Green-white operational shell with deep forest text and restrained intelligent green signals.
- Command-first center composition: chat composer, status, tools, checkpoints, and approval boundaries are the product.
- Flat-by-default surfaces with thin borders and tonal layering instead of decorative shadows.
- Familiar product controls using lucide icons, readable labels, and predictable active/hover states.
- Premium through precision: spacing, alignment, state feedback, and copy clarity do the work.

## 2. Colors

The palette is a restrained green-white command system: white carries the interface, mint separates work regions, deep forest text preserves authority, and green is reserved for intelligence, action, success, and focus moments.

### Primary

- **Workspace Mint** (`command-bg`): The authenticated workspace background. Use it to keep the command console calm and bright.
- **Panel White** (`panel-bg`): The main interactive surface for messages, rows, tables, cards, and inactive controls.
- **NIVA Green** (`action-surface` / `intelligent-green`): The primary action surface for send/continue buttons, logo, focus rings, and high-signal feedback.
- **Soft Mint** (`soft-mint`): Secondary support surface for previews, assistant messages, and safe system hints.

### Secondary

- **Signal Green** (`success`): Backend online, successful checks, approved state, and safe execution confirmation.
- **Risk Burgundy** (`danger`): Failed state, denied permissions, provider errors, or risky command warnings.

### Neutral

- **Shell Black** (`shell-bg`): Sidebar and structural navigation layer.
- **Composer Graphite** (`composer-bg`): Command input container and high-frequency control regions.
- **Soft Ink** (`ink`): Primary text on dark surfaces.
- **Warm Text** (`body-text`): Default product text.
- **Muted Operator** (`muted-text`): Supporting copy and secondary labels.
- **Quiet Label** (`quiet-text`): Low-emphasis metadata, plan state, and helper text.

### Named Rules

**The Intelligence Accent Rule.** Green is a signal, not wallpaper. Primary green should identify brand, action, success, or focus; low-emphasis surfaces use mint and white.

**The Bright Product Rule.** The authenticated product shell stays green-white because NIVA is meant for repeated daily work across web, extension, and desktop surfaces.

**The Legacy Color Rule.** Orange, beige, gold, and dark cinematic shells are legacy directions. New NIVA work should use white, forest green, mint, and neutral text.

## 3. Typography

**Display Font:** Georgia with Times New Roman fallback  
**Body Font:** Inter/system sans stack  
**Label/Mono Font:** ui-monospace/SFMono-Regular/Menlo only for code pills and tool names

**Character:** The product uses familiar sans typography for controls and data, with a restrained serif only for brand-level greetings and landing headlines. The serif should feel like a calm signature, not a label font.

### Hierarchy

- **Display** (500, 46px desktop / 30px mobile, 1.05): Used for the dashboard greeting and landing hero. Keep letter spacing at 0 and never use it in buttons, tables, or tool labels.
- **Headline** (800, 24px, 1.2): Used for metric values and important panel numbers.
- **Title** (760, 18px, 1.3): Used for panel titles, card headings, planner task labels, and table emphasis.
- **Body** (400, 15px, 1.48): Used for chat messages, descriptions, row content, and general prose. Keep long prose under 75ch.
- **Label** (760, 12px, 1.2): Used for metadata, tool capabilities, chips, and compact navigation support. Do not add tracked uppercase labels by reflex.

### Named Rules

**The Serif Boundary Rule.** Serif type is allowed for brand-level presence only. Product controls, labels, data, and buttons must stay in the sans stack.

**The Stable Scale Rule.** Product UI uses fixed rem/px sizing for controls. Fluid type is allowed only for first-viewport landing headlines and the top dashboard greeting.

## 4. Elevation

NIVA should be mostly flat by default. Depth is conveyed through tonal separation, 1px green-tinted borders, and component grouping. Soft shadows are allowed only when they help white surfaces separate from the mint workspace.

### Shadow Vocabulary

- **Soft Workspace Panel** (`0 18px 48px rgba(8, 54, 36, 0.10)`): Main white-panel elevation over mint surfaces.
- **Subtle Control Lift** (`0 8px 24px rgba(8, 54, 36, 0.06)`): Small cards, summaries, and popup controls.
- **Modal Lift** (`0 34px 120px rgba(0, 0, 0, 0.6)`): Auth modal and blocking overlays only.

### Named Rules

**The Flat Command Rule.** Surfaces in the working dashboard are flat at rest. Use borders and tonal steps before shadows.

**The Modal Exception Rule.** Heavy shadow is reserved for blocking overlays where depth communicates interruption and focus.

## 5. Components

### Buttons

- **Shape:** Compact and familiar, with gently curved corners (`7px`) for product controls and full pills only for avatars or chips.
- **Primary:** Action Ivory on dark (`action-surface` with `action-ink`), 42px high, inline icon plus text where the command benefits from recognition.
- **Hover / Focus:** Hover shifts tone, focus uses the green ring from form controls. Loading uses the existing spinner icon but should not replace persistent state feedback.
- **Secondary / Ghost:** Dark panels (`panel-bg`, `hover-bg`) with no shadow. Ghost buttons should feel like toolbar controls, not decorative capsules.

### Chips

- **Style:** Compact, low-emphasis pills for prompt chips and code pills. Use dark graphite in the product shell and keep chip text readable.
- **State:** Selected or active chips use tonal contrast, not saturated accent fills.

### Cards / Containers

- **Corner Style:** Product containers use compact radii (`10px` or less) unless the composer needs a deliberate command-bar shape (`22px`).
- **Background:** Product surfaces use `panel-bg`, `composer-bg`, and `hover-bg`. Landing previews may use light preview surfaces, but those should not migrate into core tool views.
- **Shadow Strategy:** Follow the Flat Command Rule. Use no box-shadow for dashboard rows, cards, tables, and messages.
- **Border:** Use subtle 1px white alpha borders on dark surfaces. No colored side stripes.
- **Internal Padding:** Dense product surfaces use 13-16px; page shells use 24-28px.

### Inputs / Fields

- **Style:** Command input sits inside the 22px composer container, transparent internally, with 54px minimum height and high-contrast text.
- **Focus:** Focus should be obvious but quiet: green ring or container border shift, never a glow that competes with content.
- **Error / Disabled:** Error uses burgundy-tinted surfaces with text that remains readable. Disabled controls reduce opacity but preserve shape and label.

### Navigation

- **Style:** Left sidebar, compact icon+text rows, active state as `panel-bg` tonal fill. The nav should feel like a tool rail, not a marketing menu.
- **Typography:** Sans labels, 14-16px range, no display fonts.
- **Mobile:** Sidebar collapses into a full-width top region with a 3-column nav grid. Keep tap targets at least 44px.

### Command Composer

The composer is the signature component. It is a centered, dark rounded command region (`22px`) with a large input, checkpoint toggle, and primary send action. It should remain the strongest interactive object on the chat screen.

### Auth Modal

The modal uses the dark overlay and 12px surface radius with heavy Modal Lift. Social provider buttons are visual placeholders until OAuth is real; email auth is the functional path.

## 6. Do's and Don'ts

### Do:

- **Do** keep the authenticated product shell dark, restrained, and operational.
- **Do** make context, checkpoints, permissions, tools, memory, and backend state visible when they affect trust.
- **Do** use `intelligent-green` only for intelligence/focus moments and high-signal feedback.
- **Do** preserve familiar product affordances: icon buttons, nav rows, form inputs, status chips, tables, and modal dialogs should behave normally.
- **Do** keep component radii compact: `7px` controls, `10px` panels, `12px` modals, `22px` only for the command composer.
- **Do** use flat tonal layering over shadows in the dashboard.

### Don't:

- **Don't** make NIVA look like a generic SaaS dashboard.
- **Don't** turn the product into a decorative landing-page template.
- **Don't** reduce the experience to a normal chatbot with a few extra buttons.
- **Don't** use noisy gradients as the core product language.
- **Don't** create over-rounded card piles; anything above `22px` must have a strong reason.
- **Don't** add excessive beige or gold decoration. PRODUCT.md explicitly rejects it.
- **Don't** make product screens feel like a marketing mock instead of a working local control room.
- **Don't** hide automation behind vague magic. The user should be able to inspect context, plans, tools, permissions, and recovery.
- **Don't** use colored side stripes, gradient text, glassmorphism as default, or decorative grid/stripe backgrounds.
