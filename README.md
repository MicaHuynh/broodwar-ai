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

StarCraft: Brood War © Blizzard Entertainment. Bot chỉ chạy offline và trên ladder bot, không dùng trên Battle.net.
