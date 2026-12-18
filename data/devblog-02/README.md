# Dữ liệu của bài 5: so với bài báo năm 2017, và vì sao SCV chậm hơn probe

Xuất từ dữ liệu gốc do bot ghi, bằng `python tools/export_devblog_data.py devblog-02`. Không sửa tay.

| File | Mỗi dòng là |
|---|---|
| `matches.csv` | một trận: thí nghiệm, cách đào (`variant`), tộc, khoáng ở frame 2000, 4000 và cuối trận, commit của bot |
| `patches.csv` | một mỏ của một trận: vị trí, khoảng cách tới nhà chính, thứ hạng |
| `trips.csv.gz` | một chuyến đào của một công nhân: frame đi, frame về, thời gian từng pha |
| `track-<run_id>.csv.gz` | một công nhân ở một frame: vị trí, vận tốc, lệnh, điểm đích. Hai trận của S51, dùng cho hình tốc độ trên đường về |

Có đủ mọi trận của S42 tới S59, kể cả trận thử và trận không đạt. Tất cả ở bản đồ Astral Balance, không đối thủ:

| Thí nghiệm | Nội dung |
|---|---|
| S42 | lặp lại bài báo: để game tự chia (`builtin`) và khóa mỏ (`lock`), xây SCV từ 4 lên 18, 20 trận mỗi cách |
| S43 | chỗ đặt Supply Depot |
| S44 | 16 SCV và 16 probe đặt sẵn, đo từng mỏ |
| S45–S48, S50 | các mẹo đường đi và trả hàng, xây dần và đặt sẵn |
| S49 | gửi lại lệnh trả hàng ở một khoảng cách chung, 10–90 pixel |
| S51 | 16 SCV và 16 probe đặt sẵn, ghi từng frame cả điểm đích |
| S52–S54 | xếp sẵn lệnh sau lệnh trả hàng, không có tác dụng |
| S55, S56 | khoảng cách trả hàng riêng từng mỏ; S55 không đạt, S56 đạt |
| S57 | ghép mẹo đường đi với khoảng cách trả hàng, xây dần |
| S58 | so bốn cách ở base 2h, 20 trận mỗi cách: `lock`, `coop` (cách của bài báo, bản viết lại), `coop-return`, `tuned` (cách của tôi) |
| S58-try | trận thử khi cài cách của bài báo |
| S59, S59-try | base 8h, 3 trận mỗi cách, và trận thử |

Ví dụ, trung bình khoáng ở frame 8000 của S58, chỉ cần Python 3:

```python
import csv, statistics
rows = [r for r in csv.DictReader(open("matches.csv")) if r["experiment"] == "S58"]
for variant in ("lock", "coop", "coop-return", "tuned"):
    print(variant, statistics.mean(int(r["gathered"]) for r in rows if r["variant"] == variant))
```

Cột `gathered` không tính 50 khoáng ban đầu. Ở S44 và S55–S56, bài dùng khoáng từ frame 2000 tới 8000, tức `gathered` trừ `gathered_2000`.

Cột `bot` ghi mã commit của repo gốc. Repo công khai đã bỏ phần ghi chú khỏi lịch sử nên mã commit ở đây khác; nội dung code và ngày giờ giữ nguyên.

Không có `events.csv` (từng lệnh của từng công nhân) vì quá nặng.
