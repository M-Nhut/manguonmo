# Design System Master File — Tin Học 11 (Ứng Dụng) E-Learning LMS

> **Version 4.0 — Aero-Teal Spatial Kinetic Studio (UI/UX Pro Max)**
> **Applied Skills:** `ui-ux-pro-max`, `modern-web-guidance`
> **Target Product:** Hệ thống Quản lý Học tập, Đấu Trường Kiến Thức & Khảo thí Trực tuyến môn Tin học 11 (GDPT 2018)

---

## 1. Visual Direction & Architecture (`Aero-Teal Spatial Kinetic Studio`)

| Thuộc tính | Quy chuẩn thiết kế |
| :--- | :--- |
| **Aesthetic** | **Aero-Teal Spatial Kinetic Studio v4.0** — Nền sứ thoáng sáng (`#F2F8FA`) kết hợp lưới chấm kiến trúc (`.spatial-dot-grid`), kính mờ phân tầng (`backdrop-filter: blur(18px) saturate(160%)`) ở Guest Floating Nav, Sidebar & Topbar, dải màu thương hiệu Education Teal (`#0D9488`) + Academic Cobalt (`#0B4FD8`), nhấn Course Amber (`#D97706`) và viền phản chiếu tinh tế (`inset 0 1px 0 rgba(255,255,255,0.95)`). |
| **3D Interactive Guest Experience** | **Three.js WebGL Knowledge Core (`app/static/js/landing-3d.js`) + Canvas2D Fallback** — Mô hình 3D lõi pha lê tri thức tương tác xoay theo chuột & cảm ứng (`ResizeObserver`, tạm dừng khi khuất màn hình qua `IntersectionObserver`, tôn trọng `prefers-reduced-motion: reduce`), hỗ trợ chuyển nhanh 3 chủ đề sống (`HĐH`, `SQL`, `Anti-Cheat`). Trang Đăng nhập & Đăng ký tích hợp lõi 3D CSS Orbiting Prism (`.auth-3d-scene`). |
| **Information Architecture** | **Progressive Disclosure (Tiết lộ tăng dần)** — Ngoài cùng hiển thị gọn 7 **Chủ đề (Topic Poster Cards)** trọng tâm; bấm vào từng Chủ đề mới mở trọn bộ **Bài học dạng thẻ Poster 16:9** đầy đủ tóm tắt, video & tài liệu đính kèm. |
| **Scroll & Kinetic Motion** | **GSAP 3.12 + ScrollTrigger + Magnetic Controls + Infinite Marquee** — Thanh tiến độ cuộn toàn cục (`#global-scroll-progress`), Parallax chiều sâu (`[data-parallax]`), xuất hiện so le (`[data-reveal]`, `[data-reveal-group]`), nghiêng 3D + vệt sáng theo con trỏ (`.pro-card-tilt`), nút nam châm (`[data-magnetic]`), ánh lướt Poster (`.poster-shine`), đếm số KPI (`[data-countup]`), dải chữ chạy liên tục (`.kinetic-marquee`) và nút đầu trang (`#back-to-top-btn`). |
| **Typography** | `Be Vietnam Pro` (Display/Headings), `Inter` (Body/UI 15px–16px, `line-height: 1.65`), `JetBrains Mono` (Tabular numbers, SQL, mã PIN, số bài). |
| **Iconography & Accessibility** | 100% Vector SVG sắc nét (không dùng emoji thay icon), tương phản WCAG 2.1 AA+ (`>= 4.5:1`), skip link `#main-content`, focus ring rõ ràng (`#0D9488`), chạm tối thiểu `44×44px`, tôn trọng `@media (prefers-reduced-motion: reduce)`. |

---

## 2. Core Semantic Palette (v4.0)

| Vai trò | Mã Hex | Biến CSS |
| :--- | :--- | :--- |
| **Canvas Background** | `#F2F8FA` | `--color-bg-canvas` |
| **Card Surface** | `#FFFFFF` | `--color-bg-surface` |
| **Education Teal (Primary Accent)** | `#0D9488` / `#0F766E` | `--color-teal` / `--color-teal-dark` |
| **Academic Cobalt (Primary CTA)** | `#0B4FD8` | `--color-primary` |
| **Course Amber (Highlights)** | `#D97706` | `--color-accent` |
| **Grade Emerald (Success)** | `#047857` | `--color-success` |
| **Proctoring Rose (Danger)** | `#BE123C` | `--color-danger` |
| **Title Ink** | `#0F172A` | `--color-text-title` |
| **Body Ink** | `#334155` | `--color-text-body` |
