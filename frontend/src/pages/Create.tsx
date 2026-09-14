import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  createCharacter,
  deriveValues,
  getCharacter,
  getCreationMeta,
  updateCharacter,
  type CreationMeta,
  type DerivedValues,
} from '../api/client'
import AgentPanel from '../components/creation/AgentPanel'
import AttrPanel from '../components/creation/AttrPanel'
import AvatarPicker from '../components/creation/AvatarPicker'
import SkillPanel from '../components/creation/SkillPanel'
import { draftFromCharacter, makeDraft, type Draft } from '../components/creation/types'

export default function Create() {
  const { characterId } = useParams()
  const editingId = characterId ? Number(characterId) : null

  const [meta, setMeta] = useState<CreationMeta | null>(null)
  const [draft, setDraft] = useState<Draft | null>(null)
  const [derived, setDerived] = useState<DerivedValues | null>(null)
  const [customOcc, setCustomOcc] = useState(false)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const [savedName, setSavedName] = useState('')
  const [warnings, setWarnings] = useState<string[]>([])
  const deriveTimer = useRef<number | undefined>(undefined)

  // ① 读取建卡元数据（编辑模式再读入已有角色）
  useEffect(() => {
    let alive = true
    getCreationMeta()
      .then(async (m) => {
        if (!alive) return
        setMeta(m)
        if (editingId) {
          try {
            const r = await getCharacter(editingId)
            const base = makeDraft(m)
            setDraft({ ...base, ...draftFromCharacter(r.character) })
            const isBuiltin = m.occupations.some((o) => o.name === r.character.occupation)
            setCustomOcc(!isBuiltin && !!r.character.occupation)
          } catch {
            if (!alive) return
            setError('读取角色卡失败，已为你新建一份空白草稿')
            setDraft(makeDraft(m))
          }
        } else {
          setDraft(makeDraft(m))
        }
      })
      .catch((e: Error) => setError(`读取建卡配置失败：${e.message}`))
    return () => {
      alive = false
    }
  }, [editingId])

  // ② 派生值实时计算（防抖，服务端权威）
  useEffect(() => {
    if (!draft) return
    window.clearTimeout(deriveTimer.current)
    deriveTimer.current = window.setTimeout(() => {
      deriveValues(draft.attrs, draft.age)
        .then((r) => setDerived(r.derived))
        .catch(() => undefined)
    }, 250)
    return () => window.clearTimeout(deriveTimer.current)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [draft?.attrs, draft?.age])

  const patch = useCallback(
    (partial: Partial<Draft>) => setDraft((prev) => (prev ? { ...prev, ...partial } : prev)),
    [],
  )

  const save = async () => {
    if (!draft || saving) return
    setSaving(true)
    setError('')
    setWarnings([])
    const payload: Record<string, unknown> = {
      name: draft.name || '无名调查员',
      occupation: draft.occupation,
      age: draft.age,
      player: draft.player,
      gender: draft.gender,
      residence: draft.residence,
      birthplace: draft.birthplace,
      era: draft.era,
      education_org: draft.education_org,
      notes: draft.notes,
      attrs: draft.attrs,
      skills: draft.skills,
      skill_alloc: draft.skill_alloc ?? {},
      background: draft.background,
      equipment: draft.equipment,
      assets: draft.assets,
      avatar: draft.avatar,
    }
    if (!editingId) payload.origin = 'manual'
    try {
      const r = editingId
        ? await updateCharacter(editingId, payload)
        : await createCharacter(payload)
      setSavedName(r.character.name)
      setWarnings(r.character.warnings ?? [])
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setSaving(false)
    }
  }

  if (!meta || !draft) {
    return (
      <div className="create fade">
        <p className="lobby-hint">正在读取建卡资料……</p>
        {error && <p className="err-text">{error}</p>}
      </div>
    )
  }

  return (
    <div className="create fade">
      <div className="create-top">
        <Link to="/" className="back-link">← 返回大厅</Link>
        <h1 className="create-title title-serif">{editingId ? '编辑调查员' : '创建调查员'}</h1>
        <span className="sec-hint">1925 年 · 新英格兰 · 一切数值由规则引擎计算</span>
      </div>

      <div className="create-layout">
        <div className="create-main">
          {/* 基本信息 */}
          <section className="panel sec rise">
            <div className="sec-head">
              <h2 className="sec-title">基本信息</h2>
              <span className="sec-hint">年龄与属性在下方「属性」区调整</span>
            </div>
            <div className="grid-3">
              <div className="field">
                <label>姓名</label>
                <input className="input" value={draft.name} onChange={(e) => patch({ name: e.target.value })} />
              </div>
              <div className="field">
                <label>玩家</label>
                <input className="input" value={draft.player} onChange={(e) => patch({ player: e.target.value })} />
              </div>
              <div className="field">
                <label>性别</label>
                <input className="input" value={draft.gender} onChange={(e) => patch({ gender: e.target.value })} />
              </div>
            </div>
            <div className="grid-3" style={{ marginTop: 12 }}>
              <div className="field">
                <label>职业</label>
                <select
                  className="input"
                  value={customOcc ? '__custom__' : draft.occupation}
                  onChange={(e) => {
                    const v = e.target.value
                    if (v === '__custom__') {
                      setCustomOcc(true)
                      patch({ occupation: '' })
                    } else {
                      setCustomOcc(false)
                      patch({ occupation: v })
                    }
                  }}
                >
                  <option value="">（未选择）</option>
                  {meta.occupations.map((o) => (
                    <option key={o.id} value={o.name}>{o.name}</option>
                  ))}
                  <option value="__custom__">自定义…</option>
                </select>
                {customOcc && (
                  <input
                    className="input"
                    style={{ marginTop: 6 }}
                    placeholder="自定义职业名（技能点按通用模板分配）"
                    value={draft.occupation}
                    onChange={(e) => patch({ occupation: e.target.value })}
                  />
                )}
              </div>
              <div className="field">
                <label>住地</label>
                <input className="input" value={draft.residence} onChange={(e) => patch({ residence: e.target.value })} />
              </div>
              <div className="field">
                <label>出生地</label>
                <input className="input" value={draft.birthplace} onChange={(e) => patch({ birthplace: e.target.value })} />
              </div>
            </div>
            <div className="grid-3" style={{ marginTop: 12 }}>
              <div className="field">
                <label>时代 / 模组</label>
                <input className="input" value={draft.era} onChange={(e) => patch({ era: e.target.value })} />
              </div>
              <div className="field">
                <label>学历 / 组织</label>
                <input
                  className="input"
                  value={draft.education_org}
                  onChange={(e) => patch({ education_org: e.target.value })}
                />
              </div>
              <div className="field">
                <label>备注</label>
                <input className="input" value={draft.notes} onChange={(e) => patch({ notes: e.target.value })} />
              </div>
            </div>
          </section>

          {/* 属性 */}
          <AttrPanel
            meta={meta}
            attrs={draft.attrs}
            age={draft.age}
            derived={derived}
            onChangeAttrs={(attrs) => patch({ attrs })}
            onChangeAge={(age) => patch({ age: Math.max(15, Math.min(89, age || 30)) })}
          />

          {/* 技能 */}
          <SkillPanel
            meta={meta}
            attrs={draft.attrs}
            occupation={draft.occupation}
            skills={draft.skills}
            alloc={draft.skill_alloc}
            onChange={(skills, alloc) => patch({ skills, skill_alloc: alloc })}
          />

          {/* 背景故事 */}
          <section className="panel sec rise">
            <div className="sec-head">
              <h2 className="sec-title">背景故事</h2>
              <span className="sec-hint">填入越多，KP 越能把故事织进你的角色</span>
            </div>
            <div className="grid-3">
              {meta.background_fields.map((field) => (
                <div className="field" key={field}>
                  <label>{field}</label>
                  <textarea
                    className="textarea"
                    rows={3}
                    value={draft.background[field] ?? ''}
                    onChange={(e) =>
                      patch({ background: { ...draft.background, [field]: e.target.value } })
                    }
                  />
                </div>
              ))}
            </div>
          </section>

          {/* 装备与资产 */}
          <section className="panel sec rise">
            <div className="sec-head">
              <h2 className="sec-title">装备与资产</h2>
            </div>
            <div className="grid-2">
              <div className="field">
                <label>装备与物品</label>
                <textarea
                  className="textarea"
                  rows={3}
                  value={draft.equipment}
                  onChange={(e) => patch({ equipment: e.target.value })}
                />
              </div>
              <div className="field">
                <label>资产 / 消费水平 / 现金</label>
                <textarea
                  className="textarea"
                  rows={3}
                  value={draft.assets}
                  onChange={(e) => patch({ assets: e.target.value })}
                />
              </div>
            </div>
          </section>

          {/* 头像 */}
          <AvatarPicker meta={meta} avatar={draft.avatar} onChange={(avatar) => patch({ avatar })} />
        </div>

        {/* 智能体侧栏 */}
        <div className="create-side">
          <AgentPanel meta={meta} draft={draft} onApply={patch} />
        </div>
      </div>

      <div className="save-bar">
        {saving && <span className="msg sec-hint">正在保存……</span>}
        {!saving && savedName && (
          <span className="msg ok-text">
            《{savedName}》已保存{warnings.length > 0 ? `（${warnings.length} 条提示）` : ''}
          </span>
        )}
        {!saving && warnings.length > 0 && <span className="msg warn-text">{warnings.join('；')}</span>}
        {!saving && error && <span className="msg err-text">{error}</span>}
        <Link className="chip-btn" style={{ padding: '9px 16px' }} to="/">
          返回大厅
        </Link>
        <button className="btn btn-primary" onClick={() => void save()} disabled={saving}>
          {editingId ? '保存修改' : '保存调查员'}
        </button>
      </div>
    </div>
  )
}
