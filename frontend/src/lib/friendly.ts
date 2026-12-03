/**
 * 玩家界面只显示白话。接口报错原文（状态码、路径、字段名、堆栈）一律不展示。
 * 只有「规则说明」型的拒绝原因（例如本职点超过上限）在明确允许时才放行。
 */

const OFFLINE = '暂时连不上服务，这一步还做不了。'

/** 把任意异常收成一句给玩家看的话。 */
export function friendlyError(err: unknown, fallback: string): string {
  if (err instanceof TypeError) return OFFLINE
  return fallback
}

/**
 * 规则拒绝（如技能分配不合法）带着玩家能懂的原因，值得原样转述。
 * 只放行：含中文、较短、不像技术信息的句子；其余仍用兜底文案。
 */
export function friendlyReason(err: unknown, fallback: string): string {
  if (err instanceof TypeError) return OFFLINE
  if (!(err instanceof Error)) return fallback
  const text = err.message.trim()
  const technical = /https?:|\/api|HTTP|Traceback|Error|undefined|null|\bid\b|[{}[\]\\]|映射|须为整数|须是/i
  if (text && text.length <= 80 && /[\u4e00-\u9fa5]/.test(text) && !technical.test(text)) return text
  return fallback
}
