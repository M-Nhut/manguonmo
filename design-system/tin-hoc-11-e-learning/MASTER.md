# Design System Master File — Tin Học 11 (Ứng Dụng) E-Learning LMS

> **Version 5.0 — Minimalism & Flat Educational UI**
> **Applied Skills:** `ui-ux-pro-max`, `modern-web-guidance`
> **Target Product:** Hệ thống Quản lý Học tập, Đấu Trường Kiến Thức & Khảo thí Trực tuyến môn Tin học 11 (GDPT 2018)

---

## 1. Visual Direction & Architecture (`Minimalism & Flat Educational UI`)

| Thuộc tính | Quy chuẩn thiết kế |
| :--- | :--- |
| **Aesthetic** | Tối giản, phẳng và rõ thứ bậc; nền sáng (`#F8FAFC` / `#FFFFFF`), chữ tối, viền nhẹ; xanh dương giáo dục (`#0B4FD8`) là màu nhấn duy nhất. Không dùng gradient chữ, nền kính mờ hoặc bóng đổ dày. |
| **3D Interactive Guest Experience** | Giữ mô hình 3D kiến thức (`app/static/js/landing-3d.js`) trong khung nền sáng, dùng màu xanh dương và chuyển động tiết chế; tiếp tục hỗ trợ chuột, cảm ứng, giảm chuyển động và Canvas2D dự phòng. |
| **Information Architecture** | **Progressive Disclosure (Tiết lộ tăng dần)** — Ngoài cùng hiển thị gọn 7 **Chủ đề (Topic Poster Cards)** trọng tâm; bấm vào từng Chủ đề mới mở trọn bộ **Bài học dạng thẻ Poster 16:9** đầy đủ tóm tắt, video & tài liệu đính kèm. |
| **Motion** | Chỉ giữ chuyển động phục vụ phản hồi và điều hướng; bỏ hiệu ứng lấp lánh, nghiêng thẻ, lưới trang trí và chuyển động nền. Tôn trọng `prefers-reduced-motion: reduce`. |
| **Typography** | `Be Vietnam Pro` (Display/Headings), `Inter` (Body/UI 15px–16px, `line-height: 1.65`), `JetBrains Mono` (Tabular numbers, SQL, mã PIN, số bài). |
| **Iconography & Accessibility** | Dùng SVG cho biểu tượng điều hướng; duy trì tương phản WCAG 2.1 AA (`>= 4.5:1`), skip link `#main-content`, focus ring xanh dương rõ ràng, mục tiêu chạm tối thiểu `44×44px`, tôn trọng `prefers-reduced-motion`. |

---

## 2. Core Semantic Palette (v5.0)

| Vai trò | Mã Hex | Biến CSS |
| :--- | :--- | :--- |
| **Canvas Background** | `#F8FAFC` | `--color-bg-canvas` |
| **Card Surface** | `#FFFFFF` | `--color-bg-surface` |
| **Education Blue (Primary Accent)** | `#0B4FD8` | `--color-primary` |
| **Primary Text** | `#0F172A` | `--color-text-title` |
| **Secondary Text** | `#475569` | `--color-text-body` |
| **Borders** | `#CBD5E1` / `#E2E8F0` | `--color-border-strong` / `--color-border-subtle` |
| **Grade Emerald (Success)** | `#047857` | `--color-success` |
| **Proctoring Rose (Danger)** | `#BE123C` | `--color-danger` |
| **Title Ink** | `#0F172A` | `--color-text-title` |
