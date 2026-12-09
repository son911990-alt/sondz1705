# SLIDEFORGE AI — Step 5.3.1 Animation Consistency Audit

## Kết quả

- 70/70 tests PASS (67 test baseline + 3 test audit/repair).
- 12 slide, 123 editable objects.
- 4 Morph transitions giữ nguyên, 4 cặp nhận diện đối tượng liên tục.
- LibreOffice 25.2 render PDF 12 trang và 12 PNG thành công.
- Không phát hiện `advTm`; mọi slide giữ click-to-advance.
- Microsoft PowerPoint runtime playback: NOT TESTED.

## Bảng audit 12 slide

| Slide | Animation / Morph | Click reveal | Kết luận |
|---:|---|---:|---|
| 1 | Staged animation | 5 | Mở đầu: ảnh nền, rule, tiêu đề, phụ đề và tag xuất hiện theo lớp. |
| 2 | Staged animation | 13 | Giới thiệu: lead và ba card được reveal theo trình tự. |
| 3 | Staged animation | 3 | Nguồn của cặp Morph ảnh: reveal ảnh, caption và note trước khi chuyển cảnh Morph. |
| 4 | Morph-only by design | 0 | Đích Morph ảnh: transition-only có chủ đích; nhận diện ảnh/caption/note được giữ. |
| 5 | Staged animation | 14 | Nguồn Morph infographic: hub và bốn cụm thông tin được reveal theo trình tự. |
| 6 | Morph-only by design | 0 | Đích Morph infographic: transition-only có chủ đích; các cụm tái bố trí qua Morph. |
| 7 | Staged animation | 10 | Nguồn Morph chart: subtitle, bốn cột, nhãn và insight được reveal. |
| 8 | Morph-only by design | 0 | Đích Morph chart: transition-only có chủ đích; cột/nhãn/insight thay đổi bố cục qua Morph. |
| 9 | Staged animation | 2 | Ảnh lớn: ảnh zoom-in và caption fade theo click. |
| 10 | Morph-only by design | 0 | Đích Morph ảnh văn hóa: transition-only có chủ đích; ảnh đổi bố cục qua Morph. |
| 11 | Staged animation | 12 | Takeaways: ba nhóm thông tin được reveal tuần tự. |
| 12 | Staged animation | 4 | Kết thúc: ảnh, kicker, title và line được reveal tuần tự. |

## Slide được sửa và lý do

- Slide 1: bổ sung reveal cho ảnh nền, rule và tag; giữ hai hiệu ứng title/subtitle.
- Slide 2: thêm animation cho card đầu tiên bị bỏ sót; tăng giới hạn event để không cắt mất reveal cuối.
- Slide 3: bổ sung reveal ảnh, caption và note trước cặp Morph ảnh.
- Slide 5: bổ sung staged reveal cho hub và đủ bốn nhóm infographic; sửa giới hạn event từng làm mất hai reveal cuối.
- Slide 7: bổ sung reveal cho bốn cột, nhãn, subtitle và insight.
- Slide 12: bổ sung reveal cho ảnh, kicker và closing line, không chỉ title.

## Slide không cần animation riêng

- Slides 4, 6, 8, 10 là Morph destination slides. Chúng dùng Morph transition làm chuyển động chính; không thêm animation riêng để tránh xung đột với Morph.
- Slides 9, 11 giữ animation đã có; không thay đổi.

## Playback PowerPoint

Chưa thể xác nhận phát animation/Morph thực tế trong Microsoft PowerPoint vì môi trường không có PowerPoint desktop. XML và render tĩnh không thay thế được kiểm tra này.

### Cách kiểm tra trên PowerPoint desktop
1. Mở PPTX bằng Microsoft PowerPoint desktop, không dùng preview.
2. Vào Slide Show → From Beginning.
3. Bấm từng lần để kiểm tra reveal; không chạm phím/chuột trong vài giây để xác nhận không tự chạy.
4. Quan sát cặp 3→4, 5→6, 7→8 và 9→10; đối tượng cần di chuyển/đổi kích thước liên tục, không chỉ Fade.
5. Mở tab Animations → Animation Pane để kiểm tra thứ tự click.
6. Nếu PowerPoint hiển thị fallback Fade thay vì Morph, kiểm tra phiên bản PowerPoint và hỗ trợ Morph.

## Giới hạn còn lại

- Chưa xác minh runtime playback trên PowerPoint.
- Chart/infographic là các shape PowerPoint editable, không phải native Excel chart object.
- Không có thay đổi tính năng ngoài phạm vi audit/repair.