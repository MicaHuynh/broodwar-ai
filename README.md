# MicaptBot

Bot StarCraft: Brood War (BWAPI 4.4.0) viết bằng C# với BWAPI.NET; công cụ phân tích bằng Python.

## Yêu cầu

- .NET 10 SDK
- StarCraft: Brood War 1.16.1, BWAPI 4.4.0, Chaoslauncher (không nằm trong repo)
- Python 3.12 và [uv](https://docs.astral.sh/uv/) cho `tools/`

Cách cài: xem `KE_HOACH_CAI_DAT.md`. Lộ trình: xem `LoTrinh_BroodWarBot.md`.

## Lệnh thường dùng

```powershell
dotnet build
dotnet test
dotnet run --project src/MicaptBot
```

## Số liệu của devblog

- `data/devblog-01/`: các trận của bài "Một căn cần bao nhiêu probe?", kèm cách tính lại.
- `tools/openbw_lab/`: mô phỏng bằng [OpenBW](https://github.com/OpenBW/openbw). Cần tự build `mine_lab.exe` (`build.ps1`) và tự có file `.mpq` của game.
- `docs/decisions/`: ghi chú từng thí nghiệm.

StarCraft: Brood War © Blizzard Entertainment. Bot chỉ chạy offline và trên ladder bot, không dùng trên Battle.net.
