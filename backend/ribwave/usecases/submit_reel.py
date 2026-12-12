"""推进一条带轴。预览可播就写播出槽，否则写废组堆。两条路用同一笔连接提交。

超执照野载波频率（越界交替频率）固定走乙路径，口径写死在模块级，不按请求
切换：不硬丢原始字节，而是把原始编码字节留证在废组匣的独立草稿版本并永久
冻结；值机纠偏出修订版本帧后重过全量解码，合格才按新版本正式播出。这样做
到频段校验面、可播状态灯、正式播出册三处同时不假绿。
"""

from __future__ import annotations

from ribwave.config import Settings, isoformat, utc_now
from ribwave.repos.air_repo import AirRepo
from ribwave.repos.base import DeskConnection
from ribwave.repos.reel_repo import ReelRepo
from ribwave.repos.scrap_repo import ScrapRepo
from ribwave.repos.staff_repo import StaffRepo
from ribwave.usecases.faults import DeskFault
from ribwave.usecases.preview_group import PreviewGroup

LANES = {
    "主值": "主编码",
    "备值": "备编码",
    "夜班": "监听编码",
}

# 超执照野载波频率的落库策略。甲=硬拒不存坏字节，乙=草稿留证+纠偏修订。
# 拍定为乙，全链路只认这一处；请求里没有、也不提供能把口径改成甲的开关。
OOB_AF_POLICY = "B"
OOB_AF_REASON = "AF_RANGE"


def _oob_policy() -> str:
    if OOB_AF_POLICY != "B":
        raise RuntimeError("ribwave-09 落库策略已拍定为乙路径，不允许改成 " + OOB_AF_POLICY)
    return OOB_AF_POLICY


class SubmitReel:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.preview = PreviewGroup(settings)
        self.reels = ReelRepo()
        self.air = AirRepo()
        self.scrap = ScrapRepo()
        self.staff = StaffRepo()

    def push(
        self,
        badge: str,
        reel_no: str,
        hex_body: str,
        note: str = "",
        when: str | None = None,
        revises_ticket_id: int = 0,
    ) -> dict:
        cleaned_no = (reel_no or "").strip()
        if not cleaned_no:
            raise DeskFault(400, "带号是空的")
        if len(cleaned_no) > 40:
            raise DeskFault(400, "带号太长")
        moment = when or isoformat(utc_now())
        remark = (note or "").strip()[:200]
        with DeskConnection(self.settings.db_path) as con:
            carried = None
            if revises_ticket_id:
                carried = self.scrap.get(con, int(revises_ticket_id))
                if carried is None:
                    raise DeskFault(404, f"废组匣里没有退票 {revises_ticket_id}")
                if carried.reason_code != OOB_AF_REASON or not carried.frozen:
                    raise DeskFault(409, f"退票 {revises_ticket_id} 不是冻结中的越界频点票，不能派生修订")
            view = self.preview.run(con, hex_body)
            person = self.staff.get_by_badge(con, badge)
            lane = LANES.get(str(person["desk"]), "未排班") if person else "未排班"
            segment_addr, segment_text = _segment(view)
            verdict = "aired" if view["airable"] else "scrapped"
            reason_codes = {str(item["code"]) for item in view["reasons"]}
            is_oob = OOB_AF_REASON in reason_codes
            revision_tag = ""
            if carried is not None:
                revision_tag = _revision_tag(int(carried.id), carried.revision_count + 1)
            reel = self.reels.insert(
                con,
                reel_no=cleaned_no,
                hex_body=str(view.get("normalized") or ""),
                note=remark,
                badge=badge,
                received_at=moment,
                verdict=verdict,
                pi_hex=str(view.get("pi_hex") or ""),
                group_label=str(view.get("group_code") or ""),
                ps_text=segment_text,
                revision_of_ticket_id=int(carried.id) if carried is not None else 0,
                revision_tag=revision_tag,
            )
            aired = None
            piled = None
            if view["airable"]:
                slot = self.air.place(
                    con,
                    {
                        "reel_id": reel["id"],
                        "pi_hex": view["pi_hex"],
                        "group_code": view["group_code"],
                        "group_type": int(view["group_type"]),
                        "version": view["version"],
                        "pty": int(view["pty"]),
                        "pty_name": view["pty_name"],
                        "tp": int(view["tp"] or 0),
                        "ta": -1 if view["ta"] is None else int(view["ta"]),
                        "music": -1 if view["music"] is None else int(view["music"]),
                        "segment_addr": segment_addr,
                        "segment_text": segment_text,
                        "af_codes": ",".join(str(item["code"]) for item in view["af"]),
                        "af_text": " / ".join(str(item["label"]) for item in view["af"]),
                        "encoder_lane": lane,
                        "crc_mode": view["crc_mode"],
                        "aired_at": moment,
                        "revision_tag": revision_tag,
                    },
                )
                aired = slot.as_dict()
                if carried is not None:
                    marked = self.scrap.mark_revised(
                        con,
                        ticket_id=int(carried.id),
                        revision_reel_id=int(reel["id"]),
                        revised_at=moment,
                    )
                    if marked is None:
                        # 另一路修订已经先认领这张越界票。抛出让退出时的回滚
                        # 把本条带轴和播出槽一起撤掉，避免两路修订双影入轨。
                        raise DeskFault(409, f"退票 {carried.id} 已被另一路修订认领，本条不进正式册")
                    piled = marked.as_dict()
                    piled["reel_no"] = carried.reel_no
                    piled["replaced_by_reel_no"] = cleaned_no
            else:
                reasons = view["reasons"] or [{"code": "REJECT", "text": "不能进槽"}]
                draft_version = ""
                if is_oob:
                    _oob_policy()  # 越界频点只走乙路径：草稿留证，不硬丢原始字节
                    draft_version = _draft_version(cleaned_no, moment)
                ticket = self.scrap.pile(
                    con,
                    reel_id=int(reel["id"]),
                    reason_code=str(reasons[0]["code"]),
                    reason_text="；".join(str(item["text"]) for item in reasons),
                    pi_hex=str(view.get("pi_hex") or ""),
                    hex_body=str(view.get("normalized") or ""),
                    piled_at=moment,
                    draft_version=draft_version,
                )
                piled = ticket.as_dict()
                piled["reel_no"] = cleaned_no
        return {"reel": reel, "on_air": aired, "scrap": piled, "preview": view}


def _draft_version(reel_no: str, moment: str) -> str:
    """废组匣里独立草稿版本号。带上带轴和到台时刻，一眼能对回是哪条越界分组。"""
    stamp = moment.replace(":", "").replace("-", "").replace("+", "").replace("T", "")
    return f"DRAFT-{reel_no}-{stamp}"


def _revision_tag(ticket_id: int, ordinal: int) -> str:
    """纠偏修订版本号。ordinal 随同一张退票的修订次数递增，原版永不改号。"""
    return f"REV-{ticket_id}-{ordinal}"


def _segment(view: dict) -> tuple[int, str]:
    if view.get("ps_address") is not None and view.get("ps_pair"):
        return int(view["ps_address"]), str(view["ps_pair"])
    radio = view.get("radiotext") or None
    if radio and radio.get("clean") and radio.get("text"):
        return int(radio["address"]), str(radio["text"])
    clock = view.get("clock") or None
    if clock and clock.get("ok") and clock.get("iso"):
        return 0, str(clock["iso"])
    if view.get("ps_pair"):
        return int(view.get("ps_address") or 0), str(view["ps_pair"])
    return 0, ""
