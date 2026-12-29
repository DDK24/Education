/** 展示映射：智能体图标 / 任务状态 / 对练模式（避免页面内硬编码判断）。 */

export interface AgentBadge {
  char: string
  tone: 'blue' | 'orange' | 'green' | 'purple' | 'red'
}

const AGENT_KEY_MAP: Record<string, AgentBadge> = {
  online_marketing: { char: '营', tone: 'blue' },
  online_cs: { char: '客', tone: 'green' },
  interview: { char: '访', tone: 'purple' },
  retail_guide: { char: '导', tone: 'orange' },
  retail_member: { char: '会', tone: 'orange' },
  retail_after: { char: '售', tone: 'green' },
  sec_advisor: { char: '投', tone: 'red' },
  sec_open: { char: '开', tone: 'blue' },
  edu_consult: { char: '教', tone: 'purple' },
  edu_renew: { char: '续', tone: 'green' },
  ins_plan: { char: '保', tone: 'blue' },
  ins_claim: { char: '赔', tone: 'orange' },
}

const CATEGORY_MAP: Record<string, AgentBadge> = {
  通用: { char: '智', tone: 'blue' },
  品牌零售: { char: '零', tone: 'orange' },
  证券: { char: '证', tone: 'red' },
  教培: { char: '教', tone: 'purple' },
  保险: { char: '保', tone: 'blue' },
}

export function agentBadge(agentKey?: string, agentCategory?: string, name?: string): AgentBadge {
  if (agentKey && AGENT_KEY_MAP[agentKey]) return AGENT_KEY_MAP[agentKey]
  if (agentCategory) {
    const cat = agentCategory.split('/')[0].trim()
    if (CATEGORY_MAP[cat]) return CATEGORY_MAP[cat]
  }
  if (name) {
    const key = Object.keys(AGENT_KEY_MAP).find((k) => name.includes(k))
    if (key) return AGENT_KEY_MAP[key]
  }
  return { char: (agentCategory || name || '智').slice(0, 1), tone: 'blue' }
}

export const MODE_LABELS: Record<string, string> = {
  realtime: '实时语音',
  sentence: '一句话语音',
  text: '文本',
}

export function modeLabel(mode?: string): string {
  return MODE_LABELS[mode || ''] || '文本'
}

export function statusClass(status?: string): string {
  if (status === '进行中') return 'green'
  if (status === '已暂停') return 'orange'
  if (status === '未开始') return 'blue'
  if (status === '已结束') return 'gray'
  return 'gray'
}

export function statusColor(status?: string): string {
  if (status === '进行中') return '#0e8a76'
  if (status === '已暂停') return '#b97413'
  if (status === '未开始') return '#1657e9'
  return '#9b978d'
}

export function fmtDateTime(s?: string): string {
  return (s || '').slice(0, 16)
}

export function fmtPercentChange(v: number | null | undefined): string {
  if (v === null || v === undefined) return '—'
  const sign = v > 0 ? '+' : ''
  return `${sign}${v}%`
}
