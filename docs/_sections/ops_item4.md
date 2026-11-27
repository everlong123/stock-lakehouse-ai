### 4. Worker cua backend "mo coi" giu file log (nen launcher chay lai khong duoc)

**Triệu chứng:** `start-all.ps1` in ra
`[WARN] Backend did not start within 120s`, nhung **khong co mot dong loi nao**
trong `backend/logs/dev-backend.log`, va file log do **khong he duoc chay vao mot
byte nao** (dau moi cua no van la timestamp cua 2 ngay truoc).

**Vi sao xay ra:** Backend uvicorn tao mot nhom worker (`multiprocessing.spawn`)
de xu ly viec nang. Neu uvicorn bi tat cuong buc, nhung worker con lai khong
tu dung - chung tro thanh **process mo coi** va van giu file handle cua
`dev-backend.log` trong khi mo.

Windows then khong cho phep process moi mo cung file do de ghi them. Backend
moi chet **am tham** ngay khi bat dau, khong ghi ra du mot dong loi. Launcher
chi con cach doi port 8000 het gio -> bao "[WARN]".

Co hai nguyen nhan tach biet, ca hai deu phai giu lai:

**(a) Worker khong dung dung interpreter cua project.** File `python.exe` trong
`.venv` chi la mot *launcher* mong: no chay lai interpreter HE THONG
(`C:\Users\acer\AppData\Local\Programs\Python\Python311\python.exe`) va truyen
venv qua bien moi truong. Do do `ExecutablePath` cua worker la interpreter he
thong, **khong phai** interpreter cua venv. `stop-all.ps1` cu loc process
theo `ExecutablePath` nen bo sot chung.

**(b) WSL bi "doc" sau khi bi kill.** Khi mot lenh `wsl.exe` het gio,
`Kill()` chi giet client tren Windows, khong giet duoc phan viec that
trong VM (`wslhost.exe`). Client moi se xep hang sau con hang cu -> lenh tiep
theo tra ve `WSAETIMEDOUT` du lenh do chay tot khi go tay.

**Fix:**

1. `stop-all.ps1` - doc `home` tu `backend/.venv/pyvenv.cfg` de biet interpreter
   he thong ma venv dua tren, va coi ca hai interpreter la "cua project".
   Worker `multiprocessing.spawn` / `resource_tracker` chay bang interpreter
   do thi se bi dung dung.
2. `stop-all.ps1` - dung `taskkill /T` de giet ca **cay tien trinh** khi
   lenh WSL het gio, thay vi chi `Kill()`.
3. `scripts/wsl-command.ps1` - tach phan thuc thi ra ham `Invoke-ProjectWslOnce`
   va them vong **retry**: chi retry khi lenh that su bi TIMEOUT, khong retry
   lenh that bai voi exit code khac 0 (tranh giu loi that cua docker compose).
4. `start-all.ps1` - them ham `Release-LogFiles`: neu file log bi process cu
   giu, doi ten thanh `<ten>.<yyyyMMdd-HHmmss>.old` va tao file moi. Nhat
   lich su khong bi mat, va handle duoc giai phong.
5. `start-all.ps1` - lay dia chi WSL tu **eth0** thay vi lay "IP dau tien"
   cua `hostname -I`. `hostname -I` liet ke ca dia chi Docker bridge
   (`172.17.0.1`, `172.18.0.1`), chung tro vao container network chu khong
   phai MinIO - chon theo thu tu la xo so.

**Bang chung (do ngay 23/11/2026):**

| Muc | Truoc khi fix | Sau khi fix |
|---|---|---|
| Worker mo coi giu `dev-backend.log` | 17 process | **0** |
| Backend listen :8000 | khong (het 120s) | **7s** |
| Thong bao cua launcher | `[WARN] Backend did not start` | `[OK] API, MySQL, MinIO and web are ready` |
| `GET /api/v1/stocks/AAPL/latest` | khong tra duoc | `close: 342.56`, `source: yahoo_http`, `source_layer: gold` |

> **Cach tra loi khi thay gio hoi "sao launcher lai chay loi?"**
> *"Da xac nhan day khong phai loi cua du lieu hay cua Docker. Loi nam o
> tang viet tep: cac worker cua backend bi bo roi trong luc tat, chung giu
> file log, nen backend moi khong mo duoc file log de ghi va chet am tham.
> Toi da sua ca viec dung worker (doc interpreter that tu `pyvenv.cfg`) va
> viec giai phong file log (doi ten file dang bi giu). Bang chung: worker mo
> coi tu 17 xuong 0, backend listen :8000 sau 7 giay, va API tra ve du lieu
> that voi `source: yahoo_http`."*

> **Cach tra loi khi thay gio hoi "co gay mat du lieu khong?"**
> *"Khong. Fix nay chi dung tien trinh va doi ten file log. Kiem tra sau khi
> fix: `GET /api/v1/system/status` tra `mysql: connected`, `minio:
> connected`, `storage_backend: minio`, va so dong `gold: 115551` /
> `silver: 117241` / `bronze: 116563` - dang tang so voi lan do truoc do."*

## Thứ KHÔNG nên tắt