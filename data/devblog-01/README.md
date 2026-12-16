# Dữ liệu của bài "Một căn cần bao nhiêu probe?"

Xuất từ dữ liệu gốc do bot ghi, bằng `tools/export_devblog_data.py`. Không sửa tay.

| File | Mỗi dòng là |
|---|---|
| `matches.csv` | một trận: thí nghiệm, vị trí, số probe, khoáng ở frame 2000, 4000 và cuối trận, commit của bot |
| `patches.csv` | một mỏ của một trận: vị trí, khoảng cách tới Nexus, thứ hạng |
| `trips.csv.gz` | một chuyến đào của một probe: frame đi, frame về, thời gian từng pha |

Có đủ mọi trận của các thí nghiệm này, kể cả trận hỏng và trận của bản bot cũ:

| Thí nghiệm | Nội dung |
|---|---|
| E0 | thời gian chuyến ở từng mỏ |
| E1 | khóa mỏ so với để game tự chia, từ 4 lên 18 probe |
| E2 | thu nhập theo số probe |
| S19 | trần: 36 probe, 62.000 frame |
| S20 | chỉ khóa mỏ, và cách cũ, 18–27 probe |
| S60, S61, S63 | đường đi dò riêng ở 7h, 10h, 5h và 2h |
| S62 | cách cũ với 21 probe ở 5h và 2h, không đạt |
| SHOT | trận chụp ảnh cho bài, không dùng làm số liệu |

Tính lại các số đo chính trong bài, chỉ cần Python 3 và git:

```powershell
python tools/verify_devblog_numbers.py
```

Cột `bot` ghi mã commit của repo gốc. Repo công khai đã bỏ phần ghi chú khỏi lịch sử nên mã commit ở đây khác; nội dung code và ngày giờ giữ nguyên.

Không có `events.csv` (từng lệnh của từng probe) vì quá nặng, hơn 500 MB.
