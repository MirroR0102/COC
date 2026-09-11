import type { Scenario } from '../api/client'

interface Props {
  scenario: Scenario | null
  loading: boolean
  starting: boolean
  onClose: () => void
  onStart: (scenario: Scenario) => void
}

/** 剧本详情弹窗：只展示玩家可见内容（简介 / 开场引子 / 时代与难度）。 */
export default function ScenarioModal({ scenario, loading, starting, onClose, onStart }: Props) {
  return (
    <div className="modal-mask" onClick={onClose}>
      <div className="panel modal" onClick={(e) => e.stopPropagation()}>
        {loading || !scenario ? (
          <p className="lobby-hint">正在调阅案卷……</p>
        ) : (
          <>
            <p className="eyebrow">{scenario.era}</p>
            <h2 className="title-serif modal-title">{scenario.title}</h2>

            <div className="modal-tags">
              <span className="tag">{scenario.players}</span>
              {scenario.duration && <span className="tag">{scenario.duration}</span>}
              {scenario.difficulty && <span className="tag">{scenario.difficulty}</span>}
              {scenario.author && <span className="tag tag-ghost">作者 {scenario.author}</span>}
            </div>

            {scenario.tags.length > 0 && (
              <div className="modal-tags">
                {scenario.tags.map((t) => (
                  <span key={t} className="tag tag-ghost">
                    #{t}
                  </span>
                ))}
              </div>
            )}

            <div className="ornament">◆</div>

            <p className="modal-summary">{scenario.summary}</p>

            {scenario.intro && (
              <>
                <div className="char-section">KP 将这样开场</div>
                <p className="modal-intro">{scenario.intro}</p>
              </>
            )}

            <div className="modal-actions">
              <button className="btn" onClick={onClose}>
                返回
              </button>
              <button
                className="btn btn-primary"
                onClick={() => onStart(scenario)}
                disabled={starting}
              >
                {starting ? '正在铺开地图……' : '以此剧本开局'}
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  )
}
