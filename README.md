# 江岸发射台（RibWave）

**所属领域**：系统与存储  
**子方向**：畸形字节流 · RDS/UECP 广播分组块

值机登录后，在 RDS 组投喂里推进四块分组，到分组预览核对校验，再看正式播出册、废组匣和发射功率板。

## 一键起

```bash
docker compose up -d --build
```

浏览器打开 http://127.0.0.1:15219  
工号 `rib01`，口令 `rib01`

台面四面板同屏：登录条、带轴时间线、组块作曲、正式播出册、废组匣、发射功率针。

## 超执照野载波频率（ribwave-09）

交替频率字节域有两处：`0A` 组块 C 与 `14A` 邻台组变体 4 块 D。两处共用同一道频段校验，码折出的频点必须落在核定波段 87.6–107.9 MHz。越界时：

- 可播灯熄灭，`POST /api/studio/push` 不写正式播出册（净增 0）；
- 固定走乙路径落库：原始编码字节留证在废组匣的独立草稿版本（`draft_version`），标 `frozen=1`，原版永久冻结；
- 值机纠偏出核定波段内的频点后，以 `revises_ticket_id` 指向原退票派生修订版本；修订须重过全量解码，合格才按新版本正式入册，原票登记 `revised_by_reel_id` / `revision_count`，原始字节一字不改；
- 同一张退票只允许一路修订认领，并发第二路返回 409，避免双影入轨。

落库策略写死在 `usecases/submit_reel.py` 的 `OOB_AF_POLICY`，甲路径（硬拒不存坏字节）不提供请求开关，杜绝前后不一。

本机不打包镜像时：

```bash
pip install -r requirements.txt
set PYTHONPATH=backend
uvicorn ribwave.app:app --host 127.0.0.1 --port 15211
```

库文件默认在 `data/ribwave.sqlite`。容器里用 `RIBWAVE_DB=/data/ribwave.sqlite`。

## 接口

- `POST /api/studio/login` 工号和口令
- `GET /api/studio/me`
- `GET /api/studio/reels`
- `POST /api/studio/push` 带号、十六进制、备注；可选 `revises_ticket_id` 派生越界纠偏修订
- `POST /api/studio/decode` 预览，返回 `airable` / `af_oob`
- `GET /api/studio/on-air`
- `GET /api/studio/scrap`
- `GET /api/studio/power`
