import type { CharacterData, CreationMeta } from '../../api/client'

/** 创建页的表单草稿模型。 */
export interface Draft {
  name: string
  player: string
  gender: string
  age: number
  occupation: string
  residence: string
  birthplace: string
  era: string
  education_org: string
  notes: string
  attrs: Record<string, number>
  skills: Record<string, number>
  skill_alloc?: Record<string, Record<string, number>>
  background: Record<string, string>
  equipment: string
  assets: string
  avatar: string
}

/** 按元数据生成一份空白草稿（技能=基础值、属性=50）。 */
export function makeDraft(meta: CreationMeta): Draft {
  const attrs: Record<string, number> = {}
  for (const key of meta.attr_order) attrs[key] = 50
  attrs[meta.luck_key] = 50

  const skills: Record<string, number> = {}
  for (const key of meta.skill_keys) {
    const b = meta.skill_bases[key]
    skills[key] = b.kind === 'fixed' ? b.value : Math.floor((attrs[b.attr] ?? 0) / b.div)
  }

  const background: Record<string, string> = {}
  for (const field of meta.background_fields) background[field] = ''

  return {
    name: '无名调查员',
    player: '',
    gender: '',
    age: 30,
    occupation: '',
    residence: '',
    birthplace: '',
    era: '',
    education_org: '',
    notes: '',
    attrs,
    skills,
    background,
    equipment: '',
    assets: '',
    avatar: '',
  }
}

/** 把后端角色卡（智能体初稿 / 已有角色）映射为草稿补丁。 */
export function draftFromCharacter(c: CharacterData): Partial<Draft> {
  const partial: Partial<Draft> = {}
  if (c.name) partial.name = c.name
  if (c.occupation) partial.occupation = c.occupation
  if (c.age) partial.age = c.age
  if (c.gender) partial.gender = c.gender
  if (c.player) partial.player = c.player
  if (c.residence) partial.residence = c.residence
  if (c.birthplace) partial.birthplace = c.birthplace
  if (c.era) partial.era = c.era
  if (c.education_org) partial.education_org = c.education_org
  if (c.notes) partial.notes = c.notes
  if (c.attrs && Object.keys(c.attrs).length > 0) partial.attrs = c.attrs
  if (c.skills && Object.keys(c.skills).length > 0) partial.skills = c.skills
  if (c.skill_alloc && Object.keys(c.skill_alloc).length > 0) partial.skill_alloc = c.skill_alloc
  if (c.background && Object.keys(c.background).length > 0) partial.background = c.background
  if (c.equipment) partial.equipment = c.equipment
  if (c.assets) partial.assets = c.assets
  if (c.avatar) partial.avatar = c.avatar
  return partial
}
