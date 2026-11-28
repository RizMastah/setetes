# DESIGN.md — Setetes frontend

Visual and UX direction for `web/`. Use together with the **frontend-design** skill; where they conflict, this file wins.

## 1. Who we design for

- **Donors:** ordinary Indonesian adults, mostly on mid-range Android phones, often on mobile data. Many are not tech-savvy. They want two answers fast: "Can I donate yet?" and "Where and when?"
- **The public:** people checking whether a blood type is available, sometimes under stress because a family member needs blood.
- **Staff** use Django Admin, not this frontend.

Design consequence: **mobile-first, fast, calm, and very clear.** Every key screen answers one question at a glance.

## 2. Personality

Trustworthy public service with human warmth. Think a well-designed city service or community health initiative, not a startup landing page and not a hospital form.

- **Calm, not alarming.** Red is meaningful in this domain; use it sparingly so "critical" actually stands out.
- **Warm and communal.** Copy speaks like a friendly neighbor: "Terima kasih sudah peduli", not "Submit successful".
- **Honest.** Always show when stock data was last updated. Label eligibility rules as configurable demo values.

Avoid: generic SaaS gradients, glassmorphism, stock photos of blood bags or needles, heavy 3D, dark-mode-only design, decorative animation on data.

## 3. Language and copy

- UI in **Bahasa Indonesia**. Keep all strings in one file (`web/lib/i18n/id.ts`) for a future English version.
- Short, plain sentences. Use "kamu" consistently.
- Examples:
  - Eligibility: "Kamu bisa donor lagi mulai **12 Januari 2027** (45 hari lagi)."
  - Empty state: "Belum ada acara donor di wilayahmu bulan ini."
  - Urgent request: "Dibutuhkan 3 kantong darah O+ di UDD Demo Tangerang Selatan sebelum Jumat."
- Use medical terms only where needed, with a short explanation on first use (e.g. "PRC (sel darah merah pekat)").

## 4. Visual system

Define everything as design tokens (CSS variables / Tailwind theme). Exact values are for the frontend-design skill to refine; keep the intent.

- **Base:** warm off-white background, near-black warm text, one neutral grey scale.
- **Primary brand color:** a deep, slightly muted red (not pure #FF0000), used for brand marks, primary buttons, and links.
- **Status colors for stock** (must also differ in icon and label, never color alone):
  - `Aman` (safe) — green, check icon
  - `Menipis` (low) — amber, half-filled icon
  - `Kritis` (critical) — red, alert icon, the only place red is used at full strength
- **Typography:** one friendly, highly legible sans-serif for everything (Google Fonts / Fontshare), with a strong weight for headings. Use tabular numerals for counts and dates. Base size 16 px on mobile; never below 14 px.
- **Shape:** soft rounded corners, generous padding, clear separation between cards. Touch targets ≥ 44 × 44 px.
- **Iconography:** one consistent outline icon set (e.g. Lucide). A simple drop motif may be the logo; no anatomical or graphic imagery.
- **Illustration:** optional, simple flat illustrations of people and community, never of needles or blood.

## 5. Key screens

### 5.1 Home / Stock board (public)
- Hero: one-line purpose ("Lihat stok darah dan jadwal donor di sekitarmu") + region selector + "Cari acara donor" button.
- **Stock board** is the core of the page: 8 blood types (A+, A−, B+, B−, AB+, AB−, O+, O−) as a grid of cards. Each card shows the blood type large, status label + icon, number of bags, and component filter (WB / PRC / TC / FFP).
- Show "Diperbarui 2 jam lalu" per unit. If data is older than 24 hours, show a neutral warning.
- Below: upcoming events (next 3) and a short "Kenapa donor darah?" section.

### 5.2 Event list and detail (public)
- Filter by city/kecamatan and date. List items show date, time range, location, organizer unit, remaining slots.
- Detail page: map link (external), slot picker with remaining capacity per slot, clear "Booking slot" call to action. Disabled state explains why (not logged in / not eligible yet / full).

### 5.3 Donor dashboard
- Top card answers "Can I donate?":
  - Eligible: green state, "Kamu sudah bisa donor lagi", button to find an event.
  - Not yet: countdown ring or bar to the next eligible date, with the reason in plain words.
- Next booking card with date, place, and cancel option.
- Donation history as a simple timeline; total donations shown as a friendly milestone ("5x donor — terima kasih!"), not gamified to excess.
- Urgent requests matching the donor's blood type and area, with "Saya bisa datang" / "Tidak bisa" buttons.

### 5.4 Auth and profile
- Register in short steps: account → personal data → blood type ("Belum tahu" allowed) → region → notification consent (unchecked by default, explained).
- Show how each piece of data is used, in one line under the field.

## 6. Data visualization

- Stock trend (nice to have): small line chart per blood type for the last 30 days, with the "low" and "critical" thresholds as reference lines.
- Label axes in Indonesian, show units ("kantong"), start the y-axis at zero.
- Charts must have a text summary for screen readers.

## 7. Motion

- Subtle and functional only: page transitions under 200 ms, a soft fade-in for cards, a gentle pulse on the "Kritis" badge (disabled under reduced motion).
- No parallax, no scroll-jacking, no animated numbers that delay reading data.

## 8. Accessibility and performance

- WCAG AA contrast for text and status labels; status never conveyed by color alone.
- Full keyboard navigation, visible focus rings, semantic headings (one `h1` per page), labels on every form field, clear error messages next to the field.
- Lighthouse mobile targets: Performance ≥ 90, Accessibility ≥ 95.
- Server-render public pages (stock board, events) for speed and SEO; client-side only where interaction requires it.
- Test at 360, 768, and 1280 px widths.

## 9. States to design for every screen

Loading (skeletons, not spinners on full pages), empty, error (with retry), offline/slow network, not logged in, not eligible, slot full, stale data.

## 10. Footer and trust

- Footer note on every page: "Setetes adalah proyek portofolio. Data yang ditampilkan adalah data contoh. Bukan layanan resmi PMI."
- Link to the GitHub repo and API docs.
