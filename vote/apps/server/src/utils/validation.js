const { z } = require("zod");

const voteOptionSchema = z.object({
  content: z.string().trim().min(1, "选项内容不能为空").max(60, "单个选项最多 60 字"),
  sortOrder: z.number().int().min(1).max(99).optional(),
  imageUrl: z.string().url("图片地址必须是有效 URL").optional().or(z.literal(""))
});

const createVoteSchema = z
  .object({
    title: z.string().trim().min(1, "标题必填").max(60, "标题最多 60 字"),
    description: z.string().max(500, "说明最多 500 字").optional().or(z.literal("")),
    expectedParticipants: z.number().int().min(0).max(100000).default(0),
    maxParticipants: z.number().int().min(2).max(100000).nullable().optional(),
    startTime: z.string().datetime({ offset: true }),
    endTime: z.string().datetime({ offset: true }),
    voteType: z.enum(["single", "multiple"]),
    maxSelect: z.number().int().min(1).max(20),
    isAnonymous: z.boolean().default(true),
    allowLiveResult: z.boolean().default(true),
    allowRevisit: z.boolean().default(true),
    needPasscode: z.boolean().default(false),
    passcode: z.string().min(1).max(32).optional().or(z.literal("")),
    limitByDevice: z.boolean().default(true),
    limitByIp: z.boolean().default(false),
    resultVisibleAfterEnd: z.boolean().default(true),
    options: z.array(voteOptionSchema).min(2, "至少需要 2 个选项").max(20, "最多 20 个选项")
  })
  .superRefine((data, ctx) => {
    const start = new Date(data.startTime).getTime();
    const end = new Date(data.endTime).getTime();
    if (Number.isNaN(start) || Number.isNaN(end)) {
      ctx.addIssue({
        code: "custom",
        path: ["startTime"],
        message: "开始/结束时间格式不正确"
      });
      return;
    }
    if (end <= start) {
      ctx.addIssue({
        code: "custom",
        path: ["endTime"],
        message: "结束时间必须晚于开始时间"
      });
    }
    if (data.voteType === "single" && data.maxSelect !== 1) {
      ctx.addIssue({
        code: "custom",
        path: ["maxSelect"],
        message: "单选投票最多可选项必须是 1"
      });
    }
    if (data.voteType === "multiple" && data.maxSelect < 2) {
      ctx.addIssue({
        code: "custom",
        path: ["maxSelect"],
        message: "多选投票最多可选项至少是 2"
      });
    }
    if (data.maxSelect > data.options.length) {
      ctx.addIssue({
        code: "custom",
        path: ["maxSelect"],
        message: "最多可选项不能大于总选项数"
      });
    }
    if (data.maxParticipants != null && data.expectedParticipants > data.maxParticipants) {
      ctx.addIssue({
        code: "custom",
        path: ["maxParticipants"],
        message: "预计参与人数不能超过最大参与人数上限"
      });
    }
    if (data.needPasscode && !data.passcode) {
      ctx.addIssue({
        code: "custom",
        path: ["passcode"],
        message: "已开启口令参与，请填写口令"
      });
    }
  });

const submitVoteSchema = z.object({
  optionIds: z.array(z.string()).min(1, "至少选择 1 项").max(20, "选择项过多"),
  passcode: z.string().max(32).optional().or(z.literal(""))
});

module.exports = {
  createVoteSchema,
  submitVoteSchema
};
