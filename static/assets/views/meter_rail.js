window.MeterRail = {
  props: {
    power: { type: Array, default: () => [] },
    onAir: { type: Array, default: () => [] },
    scrap: { type: Array, default: () => [] },
  },
  emits: ["revise"],
  computed: {
    aired() {
      const seen = new Set();
      const rows = [];
      for (const slot of this.onAir) {
        const key = (slot.pi_hex || "") + ":" + slot.id;
        if (seen.has(key)) continue;
        seen.add(key);
        rows.push(slot);
      }
      return rows.slice(0, 40);
    },
    oobFreqs() {
      // 正式播出册只要落进越界频点，这一段就是假绿——按落库原始码逐字核对，
      // 不依赖拼装后的频率单，避免坏码在拼装时被悄悄丢掉。
      const codes = new Set();
      for (const slot of this.aired) {
        for (const code of this.decodeCodes(slot.af_codes)) {
          if (code.out) codes.add(code.text);
        }
      }
      return Array.from(codes);
    },
  },
  methods: {
    width(needle) {
      const ratio = Number(needle.ratio) || 0;
      return Math.max(4, Math.min(100, Math.round(ratio * 100))) + "%";
    },
    music(slot) {
      if (slot.music === 1) return "音乐";
      if (slot.music === 0) return "语音";
      return "";
    },
    decodeCodes(raw) {
      if (!raw) return [];
      const rows = [];
      for (const part of String(raw).split(",")) {
        const code = Number(part);
        if (!Number.isInteger(code)) continue;
        if (code >= 1 && code <= 204) {
          const mhz = Number((87.5 + code * 0.1).toFixed(1));
          rows.push({ text: mhz.toFixed(1), out: mhz < 87.6 || mhz > 107.9, label: false });
        } else if ([0, 205, 224, 250].includes(code) || (code >= 225 && code <= 249)) {
          rows.push({ text: this.controlLabel(code), out: false, label: true });
        } else {
          rows.push({ text: '越界码' + code, out: true, label: true });
        }
      }
      return rows;
    },
    controlLabel(code) {
      if (code === 0) return '空码';
      if (code === 205) return '填充';
      if (code === 224) return '无交替';
      if (code === 250) return '中波';
      return '条数' + (code - 224);
    },
    isRevision(slot) {
      return Boolean(slot.revision_tag);
    },
    canRevise(ticket) {
      return ticket.reason_code === "AF_RANGE" && !ticket.revised_by_reel_id;
    },
  },
  template: `
    <aside class="rail stack-rail">
      <section class="rail-block">
        <header class="rail-head"><p class="eyebrow">右轨</p><h2>发射功率针</h2></header>
        <div class="rail-scroll">
          <article v-for="needle in power" :key="needle.site_code" class="needle" :class="{ hot: needle.over }">
            <header>
              <strong>{{ needle.site_name }}</strong>
              <span>{{ needle.alarm }}</span>
            </header>
            <div class="sub">{{ needle.needle_w }} / {{ needle.licensed_w }} 瓦 · 驻波 {{ needle.vswr }}</div>
            <div class="well"><span :style="{ width: width(needle) }"></span></div>
          </article>
          <p v-if="!power.length" class="empty">功率板还没有针位</p>
        </div>
      </section>
      <section class="rail-block">
        <header class="rail-head">
          <p class="eyebrow">播出账实</p>
          <h2>正式播出册</h2>
        </header>
        <div class="rail-scroll book-grid">
          <p v-if="oobFreqs.length" class="ledger-alarm">越界频点仍进册：{{ oobFreqs.join(' / ') }}</p>
          <article
            v-for="slot in aired"
            :key="slot.id"
            class="slot-card"
            :class="{ revised: isRevision(slot) }"
          >
            <strong>{{ slot.call_name || slot.pi_hex }} · {{ slot.group_code }}</strong>
            <span class="sub">{{ slot.encoder_lane }} · {{ slot.pty_name }} {{ music(slot) }}</span>
            <span class="ps" v-if="slot.ps_assembled">节目名 {{ slot.ps_assembled }}</span>
            <span class="ps" v-else-if="slot.segment_text">{{ slot.segment_text }}</span>
            <span class="rev-badge" v-if="isRevision(slot)">纠偏修订 {{ slot.revision_tag }}</span>
            <div class="freq" v-if="decodeCodes(slot.af_codes).length">
              <i
                v-for="(code, index) in decodeCodes(slot.af_codes)"
                :key="index"
                :class="{ out: code.out, ctrl: code.label }"
              >{{ code.text }}</i>
            </div>
          </article>
          <p v-if="!aired.length" class="empty">正式播出册还是空的</p>
        </div>
      </section>
      <section class="rail-block">
        <header class="rail-head">
          <p class="eyebrow">越界留证</p>
          <h2>废组匣</h2>
        </header>
        <div class="rail-scroll">
          <article v-for="ticket in scrap" :key="ticket.id" class="scrap-card">
            <strong>{{ ticket.reel_no || ('带轴 ' + ticket.reel_id) }}</strong>
            <span class="ps">{{ ticket.reason_text }}</span>
            <span class="draft" v-if="ticket.draft_version">草稿 {{ ticket.draft_version }}</span>
            <span class="draft" v-if="ticket.revised_by_reel_id">
              已由修订 {{ ticket.revised_by_reel_id }} 顶替 · 原版{{ ticket.frozen ? '永久冻结' : '未冻结' }}
            </span>
            <span class="draft" v-else-if="ticket.draft_version && ticket.frozen">原版永久冻结</span>
            <button
              v-if="canRevise(ticket)"
              class="ghost revise-btn"
              type="button"
              @click="$emit('revise', ticket)"
            >发起纠偏修订</button>
          </article>
          <p v-if="!scrap.length" class="empty">废组匣是空的</p>
        </div>
      </section>
    </aside>
  `,
};
