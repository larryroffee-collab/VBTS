/* ============================================================
 * 视触觉情报站 · 数据源
 * ------------------------------------------------------------
 * 由 WorkBuddy 每日定时任务自动追加新条目（新的在最前面）。
 * 手动修改时注意：
 *  1) 只用英文双引号，最后一项后面不要留逗号，否则整站白屏；
 *  2) date 用 YYYY-MM-DD，前端按它分组排序；
 *  3) 改完跑 scripts\check_data.ps1 自检。
 * ============================================================ */

window.DIGEST = {
  "updated": "2026-12-28T17:23:42+08:00",
  "items": [
    {
      "id": "2026-12-27-naver-opengraphlabs",
      "date": "2026-12-27",
      "category": "funding",
      "company": "NAVER × OpenGraph Labs",
      "title": "NAVER 以 Pre-Seed 轮投资触觉数据手套公司 OpenGraph Labs，金额未披露",
      "summary": "首尔经济日报 12 月 27 日报道，NAVER 以 Pre-Seed 轮入股硅谷触觉数据公司 OpenGraph Labs，金额未披露；该公司 2025 年 12 月由三名韩国创业者创办，6 个月内成为英伟达官方合作伙伴，并计划 2027 年 2 月在美国启动 Seed 轮。OpenGraph Labs 用自研触觉手套在制造现场采集人手抓取数据，触觉采样率 1000 Hz、视频 60 Hz 并对齐到同一时钟，公司公开的数据集规模为 1.28 小时。CEO 金周浩称已拿下美国五大科技巨头中的四家客户，NAVER 看重其数据采集成长性，观察人士预期双方会在机器人、数字孪生和物流自动化上继续合作。",
      "why": "这单金额没披露，但方向明确：资本开始按“可训模型的同步触觉数据”给手套和夹爪定价，而不是按传感器颗数。做视触觉器件的人要盯两件事——一是其 1000 Hz 触觉与 60 Hz 视频同轴对齐、先放 1.28 小时小数据集做验证的打法，这是数采工具进客户的最小门槛，值得照抄；二是 6 个月进英伟达官方伙伴名单的背书路径，说明生态认证比参数表更快换来订单，国内器件厂应尽早把接口与时间戳规范对齐主流具身模型团队。",
      "metrics": {
        "轮次": "Pre-Seed",
        "金额": "未披露",
        "投资方": "NAVER",
        "成立时间": "2025 年 12 月",
        "触觉采样率": "1000 Hz",
        "视频帧率": "60 Hz",
        "公开数据集": "1.28 小时",
        "客户": "美国五大科技公司中的 4 家（公司口径）"
      },
      "sources": [
        {
          "title": "NAVER Invests in Tactile Data Startup Backed by Nvidia（Seoul Economic Daily，2026-12-27）",
          "url": "https://en.sedaily.com/business/2026/12/27/naver-invests-in-tactile-data-startup-backed-by-nvidia",
          "tier": "A"
        },
        {
          "title": "NAVER backs OpenGraph Labs, a startup that records touch for robots（MEKAWIRE，2026-12-27）",
          "url": "https://mekawire.com/news/naver-invests-opengraph-labs-tactile-glove-robot-training-data-pre-seed-amount-undisclosed-reported-20261227",
          "tier": "B"
        }
      ],
      "confidence": "已证实",
      "tags": [
        "触觉手套",
        "触觉数据",
        "融资",
        "OpenGraph Labs"
      ]
    },
    {
      "id": "2026-12-27-samsung-mecha-paxini",
      "date": "2026-12-27",
      "category": "funding",
      "company": "三星电子 / Mecha AI / 帕西尼",
      "title": "三星加注美国 Mecha AI、投资帕西尼；帕西尼自贡 1.5 万平方米触觉数据工厂投产",
      "summary": "首尔经济日报 12 月 27 日报道，三星电子近期追加投资美国机器人数据公司 Mecha AI，并据中国媒体消息投资了帕西尼；同日该报称现代旗下波士顿动力、三星 Hand Lab 与特斯拉正竞相补齐触觉传感与数据能力。帕西尼 12 月 22 日在四川自贡启用约 15,000 平方米数据采集工厂，计划投入 300 名专职采集人员，年产数亿条触觉、视觉与动作数据。BitCrux 估算触觉数据每小时售价最高约为立体第一视角视频数据的 10 倍，相关设备市场预计从 2026 年的 1.132 亿美元增至 2036 年的 9.106 亿美元。",
      "why": "三星、现代-波士顿动力、特斯拉买的不只是传感器，而是数据工厂本身：单厂 1.5 万平方米、300 人、年产数亿条，说明触觉数据的瓶颈在人力与可佩戴器件的耐久，不在算法。对做器件的人这是两个可执行判断：一是供数采用途的指端与手套必须优先做长时佩戴不疲劳、批次一致性和时间同步，否则进不了这种万平米级采集产线；二是当触觉数据时价能到视频的约 10 倍，传感器厂商应尽快把器件、数采工具和数据服务打包报价，只卖硬件会被下游的数据口径压价。还要注意帕西尼既做触觉传感器又自建数据工厂，头部对手已在向数据侧垂直整合。",
      "metrics": {
        "三星动作": "追加投资 Mecha AI（金额未披露）、投资帕西尼",
        "帕西尼数据工厂": "约 15,000 平方米，2026-12-22 投产",
        "采集人员": "300 人",
        "年数据量": "数亿条",
        "触觉数据时价": "最高约为立体第一视角视频的 10 倍（BitCrux 估）",
        "设备市场": "2026 年 1.132 亿美元 → 2036 年 9.106 亿美元"
      },
      "sources": [
        {
          "title": "After Robot Hands, the Next Frontier Is Touch: Hyundai, Samsung Eye Tactile Data（Seoul Economic Daily，2026-12-27）",
          "url": "https://en.sedaily.com/business/2026/12/27/after-robot-hands-comes-touch-hyundai-samsung-chase-tactile",
          "tier": "A"
        },
        {
          "title": "人形机器人“触觉”争夺战升温，数据采集成为新赛道，现代、三星、特斯拉竞相布局（东方财富转载财闻，2026-12-28）",
          "url": "https://finance.eastmoney.com/a/202612283965445231.html",
          "tier": "B"
        }
      ],
      "confidence": "单一来源",
      "tags": [
        "触觉数据",
        "帕西尼",
        "三星",
        "战略投资"
      ]
    }
  ],
  "weekly": null
};
