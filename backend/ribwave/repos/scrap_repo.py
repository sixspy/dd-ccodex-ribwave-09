"""废组匣。

越界交替频率的分组落在乙路径：原始编码字节作为独立草稿版本留证，
冻结标记置位，原版永久冻结；值机纠偏后派生修订版本，原票记下被哪条
修订带轴顶替、修订过几次。一条带轴只堆一张退票，原因正文把全部判语接在一起。
"""

from __future__ import annotations

from ribwave.domain.models import ScrapTicket
from ribwave.repos.base import DeskConnection


class ScrapRepo:
    def pile(
        self,
        con: DeskConnection,
        reel_id: int,
        reason_code: str,
        reason_text: str,
        pi_hex: str,
        hex_body: str,
        piled_at: str,
        draft_version: str = "",
    ) -> ScrapTicket:
        cur = con.execute(
            """
            INSERT INTO reject_pile(
                reel_id, reason_code, reason_text, pi_hex, hex_body, piled_at,
                draft_version, frozen, revised_by_reel_id, revised_at, revision_count
            ) VALUES (?,?,?,?,?,?,?,1,0,'',0)
            """,
            (int(reel_id), reason_code, reason_text, pi_hex, hex_body, piled_at, draft_version),
        )
        row = con.one("SELECT * FROM reject_pile WHERE id = ?", (int(cur.lastrowid),))
        return ScrapTicket.from_mapping(row or {})

    def get(self, con: DeskConnection, ticket_id: int) -> ScrapTicket | None:
        row = con.one("SELECT * FROM reject_pile WHERE id = ?", (int(ticket_id),))
        if row is None:
            return None
        return ScrapTicket.from_mapping(row)

    def set_draft_version(self, con: DeskConnection, ticket_id: int, draft_version: str) -> ScrapTicket | None:
        """给越界频点退票登记独立草稿版本号。原始编码字节不动，只挂版本标。"""
        con.execute(
            "UPDATE reject_pile SET draft_version = ? WHERE id = ?",
            (draft_version, int(ticket_id)),
        )
        return self.get(con, ticket_id)

    def mark_revised(
        self,
        con: DeskConnection,
        ticket_id: int,
        revision_reel_id: int,
        revised_at: str,
    ) -> ScrapTicket | None:
        """原越界版本永久冻结，只登记被哪条修订带轴顶替，绝不覆盖原始字节。

        以 revision_count 作乐观锁：只有从 0 认领成功的那一路修订能入轨，
        并发第二路会拿到 None，调用方据此回滚，避免两路修订双影进正式册。
        """
        cur = con.execute(
            """
            UPDATE reject_pile
            SET revised_by_reel_id = ?, revised_at = ?, revision_count = revision_count + 1, frozen = 1
            WHERE id = ? AND revision_count = 0
            """,
            (int(revision_reel_id), revised_at, int(ticket_id)),
        )
        if cur.rowcount != 1:
            return None
        return self.get(con, ticket_id)

    def list_recent(self, con: DeskConnection, limit: int = 80) -> list[ScrapTicket]:
        rows = con.all(
            """
            SELECT p.*, r.reel_no AS reel_no
            FROM reject_pile p
            JOIN incoming_reels r ON r.id = p.reel_id
            ORDER BY p.piled_at DESC, p.id DESC
            LIMIT ?
            """,
            (int(limit),),
        )
        return [ScrapTicket.from_mapping(row) for row in rows]
