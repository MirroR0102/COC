import type { Occupation } from '../api/client'
import { slotText } from '../api/client'

export type AllocRow = {
  id: string
  hint: string
  name: string
  occ: number
  interest: number
  options: string[] | null
}

const SOCIAL = ['取悦', '话术', '恐吓', '说服']

let sequence = 0

function nextId(): string {
  sequence += 1
  return `skill-${sequence}`
}

export function blankRow(hint: string): AllocRow {
  return { id: nextId(), hint, name: '', occ: 0, interest: 0, options: null }
}

export function rowsFor(occupation: Occupation): AllocRow[] {
  const rows: AllocRow[] = [
    {
      id: nextId(),
      hint: `须落在 ${occupation.credit[0]}–${occupation.credit[1]}`,
      name: '信用评级',
      occ: occupation.credit[0],
      interest: 0,
      options: null,
    },
  ]
  for (const token of occupation.slots) rows.push(...rowsFromToken(token))
  return rows
}

function rowsFromToken(token: string): AllocRow[] {
  if (token.startsWith('social*')) {
    const count = Number(token.slice(7)) || 1
    return Array.from({ length: count }, () => ({
      id: nextId(),
      hint: '社交技能',
      name: SOCIAL[0],
      occ: 0,
      interest: 0,
      options: SOCIAL,
    }))
  }
  if (token.startsWith('free*')) {
    const count = Number(token.slice(5)) || 1
    return Array.from({ length: count }, () => blankRow('自选技能，使用规则表里的名称'))
  }
  if (token.startsWith('one:') || token.startsWith('pick')) {
    const count = token.startsWith('pick') ? Number(token.split(':')[0]?.slice(4)) || 1 : 1
    const rest = token.startsWith('one:') ? token.slice(4) : (token.split(':')[1] ?? '')
    const options = rest.split('|').filter(Boolean).map(submitName)
    return Array.from({ length: count }, () => ({
      id: nextId(),
      hint: slotText(token),
      name: options[0] ?? '',
      occ: 0,
      interest: 0,
      options,
    }))
  }
  if (token.includes('*') && !token.includes('~')) {
    const [group, countText] = token.split('*')
    const count = Number(countText) || 1
    return Array.from({ length: count }, () => blankRow(`${group} 需要写明专攻，例如 ${group}（专攻名）`))
  }
  if (!token.includes('~') && isOpenGroup(token)) {
    return [blankRow(`${token} 需要写明专攻，例如 ${token}（专攻名）`)]
  }
  return [
    {
      id: nextId(),
      hint: '本职技能',
      name: submitName(token),
      occ: 0,
      interest: 0,
      options: null,
    },
  ]
}

function isOpenGroup(token: string): boolean {
  return ['格斗', '射击', '艺术与手艺', '科学', '语言（其他）', '生存', '驾驶'].includes(token)
}

function submitName(token: string): string {
  if (!token.includes('~')) return token
  const [group, specialty] = token.split('~')
  if (group === '语言（其他）') return `外语（${specialty}）`
  return `${group}（${specialty}）`
}

export const INVESTIGATOR_KEY = 'coc-investigator-draft'
