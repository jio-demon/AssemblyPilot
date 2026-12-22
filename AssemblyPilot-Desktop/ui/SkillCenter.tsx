import React, {useEffect, useState} from 'react'
import {
  BookOpen, Box, Boxes, CircuitBoard, FileSearch, FolderInput, Layers3,
  RotateCcw, Save, Scale, Search, ShieldCheck, SlidersHorizontal, Wrench, X
} from 'lucide-react'
import './skillcenter.css'

const icons: Record<string, typeof Box> = {
  analyze: FileSearch, parts: Boxes, board: Layers3, shell: Box,
  assembly: Wrench, verify: ShieldCheck, optimize: SlidersHorizontal, pcb: CircuitBoard
}

type Props = {skills: any[], send: (action: string, args?: any) => void}
type Draft = {original: string, text: string}

export default function SkillCenter({skills, send}: Props) {
  const [selected, setSelected] = useState('')
  const [query, setQuery] = useState('')
  const [page, setPage] = useState<'body' | 'references' | 'license'>('body')
  const [drafts, setDrafts] = useState<Record<string, Draft>>({})
  const [confirmReset, setConfirmReset] = useState(false)
  const current = skills.find(skill => skill.id === selected) ?? skills[0]
  const id = current?.id
  const draft = drafts[id]
  const body = draft?.text ?? current?.body ?? ''
  const dirty = !!current && body !== current.body
  const conflict = dirty && draft?.original !== current.body
  const refs = Object.entries<string>(current?.references ?? {})
  const keyword = query.trim().toLowerCase()
  const visible = skills.filter(skill =>
    [skill.name, skill.id, skill.author, skill.description].join(' ').toLowerCase().includes(keyword))

  useEffect(() => {
    setDrafts(previous => {
      const next = {...previous}
      for (const skill of skills) {
        if (next[skill.id]?.text === skill.body) delete next[skill.id]
      }
      return next
    })
  }, [skills])

  function selectSkill(key: string) {
    setSelected(key)
    setPage('body')
    setConfirmReset(false)
  }

  function edit(text: string) {
    setConfirmReset(false)
    setDrafts(previous => {
      const next = {...previous}
      if (text === current.body) delete next[id]
      else next[id] = {original: previous[id]?.original ?? current.body, text}
      return next
    })
  }

  function save() {
    if (dirty && !conflict && body.trim()) send('aiSkillUpdate', {id, enabled: current.enabled, body})
  }

  return <div className="ap-skills">
    <div className="aps-library">
      <label className="aps-search">
        <Search/>
        <input type="search" aria-label="搜索技能" placeholder="搜索技能或作者" value={query}
          onChange={event => setQuery(event.target.value)}/>
      </label>
      <div className="aps-count">
        <span>{keyword ? `搜索结果 · ${visible.length}` : `全部技能 · ${skills.length}`}</span>
        <span>{skills.filter(skill => skill.enabled).length} 已启用</span>
      </div>
      <div className="aps-list" aria-label="技能列表">
        {visible.map(skill => {
          const Icon = skill.builtin ? icons[skill.task] ?? BookOpen : BookOpen
          const unsaved = drafts[skill.id] && drafts[skill.id].text !== skill.body
          return <button type="button" key={skill.id} aria-pressed={skill.id === id}
            title={`${skill.name} · ${skill.enabled ? '已启用' : '已停用'}${unsaved ? ' · 未保存' : ''}`}
            onClick={() => selectSkill(skill.id)}>
            <Icon/><span>{skill.name}</span>
            {unsaved && <i aria-label="未保存" className="aps-pending"/>}
            <i className={skill.enabled ? 'aps-on' : 'aps-off'} aria-label={skill.enabled ? '已启用' : '已停用'}/>
          </button>
        })}
        {!visible.length && <div className="aps-empty">{keyword ? '未找到匹配的技能' : '暂无技能'}</div>}
      </div>
      <button type="button" className="aps-import" onClick={() => send('aiSkillImport')}
        title="选择含 SKILL.md 的文件夹，仅导入文本规则和参考资料">
        <FolderInput/>导入技能文件夹
      </button>
    </div>
    {!current ? <div className="aps-empty">选择包含 SKILL.md 的文件夹导入技能</div> :
      <div className="aps-detail">
        <div className="aps-heading">
          <div className="aps-title" title={current.name}>{current.name}</div>
          <span className="aps-badge">{current.builtin ? '内置' : '导入'}</span>
          {current.modified && <span className="aps-badge">已修改</span>}
          <button type="button" className="aps-switch" role="switch" aria-checked={current.enabled}
            aria-label={`启用${current.name}`} title={current.builtin ? '停用后，对应的主任务将不可用' : '启用后可作为补充技能选择'}
            onClick={() => send('aiSkillUpdate', {id, enabled: !current.enabled, body: current.body})}>
            {current.enabled ? '已启用' : '已停用'}<i/>
          </button>
        </div>
        <div className="aps-description">{current.description}</div>
        <div className="aps-tabs" aria-label="技能内容">
          <button type="button" aria-pressed={page === 'body'} onClick={() => setPage('body')}>
            <BookOpen/>技能正文
          </button>
          {!!refs.length && <button type="button" aria-pressed={page === 'references'} onClick={() => setPage('references')}>
            <Layers3/>参考资料 · {refs.length}
          </button>}
          <button type="button" aria-pressed={page === 'license'} onClick={() => setPage('license')}>
            <Scale/>来源与许可
          </button>
        </div>
        {page === 'body' ? <textarea key={id} className="aps-body" aria-label="技能正文" spellCheck={false}
          value={body} onChange={event => edit(event.target.value)}
          onKeyDown={event => {
            if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's') {
              event.preventDefault()
              save()
            }
          }}/> :
          <div key={id + page} className="aps-info" tabIndex={0}>
            {page === 'references' ? refs.map(([name, text]) =>
              <div key={name}><strong>{name}</strong><pre>{text}</pre></div>) :
              <>
                <dl>
                  <dt>技能标识</dt><dd>{id}</dd>
                  <dt>作者与改编</dt><dd>{current.author || '未声明'}</dd>
                  <dt>技能版本</dt><dd>{current.version || '未声明'}</dd>
                  <dt>来源</dt><dd>{current.source || '未声明'}</dd>
                  <dt>许可</dt><dd>{current.license || '未声明'}</dd>
                  {current.notes && <><dt>改编说明</dt><dd>{current.notes}</dd></>}
                </dl>
                <strong>许可与署名全文</strong>
                <pre>{current.licenseText || '此技能包未附许可全文，请向原作者确认使用和分发范围。'}</pre>
              </>}
          </div>}
        <div className="aps-actions">
          {confirmReset ? <>
            <span className="aps-message">恢复{current.builtin ? '内置' : '导入时的'}正文并启用？当前编辑将丢失。</span>
            <button type="button" onClick={() => setConfirmReset(false)}>取消</button>
            <button type="button" className="aps-save" onClick={() => {
              send('aiSkillReset', {id})
              edit(current.body)
            }}>确认重置</button>
          </> : <>
            <button type="button" disabled={!dirty && !current.modified && current.enabled}
              onClick={() => setConfirmReset(true)}><RotateCcw/>重置</button>
            <span className="aps-message" role="status">
              {conflict ? '正文已更新，请撤销草稿后重新编辑' : !body.trim() ? '正文不能为空' :
                dirty ? '有未保存的修改' : !current.enabled && current.builtin ? '已停用，对应主任务不可用' :
                current.builtin ? '编辑仅保存到本地副本' : '重置可恢复导入时的正文'}
            </span>
            {dirty && <button type="button" onClick={() => edit(current.body)}><X/>撤销草稿</button>}
            <button type="button" className="aps-save" disabled={!dirty || conflict || !body.trim()} onClick={save}>
              <Save/>保存修改
            </button>
          </>}
        </div>
      </div>}
  </div>
}
