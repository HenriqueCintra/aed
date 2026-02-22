import { useEffect, useMemo, useState } from 'react'
import './App.css'

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api'

const uploadConfigs = [
  {
    id: 'imagem',
    title: 'Foto da lousa',
    endpoint: '/gerar-da-imagem/',
    accept: 'image/*',
    helper: 'Capture a lousa limpa, com luz uniforme. A IA faz OCR e monta o resumo.'
  },
  {
    id: 'pdf',
    title: 'PDF ou slides',
    endpoint: '/gerar-do-pdf/',
    accept: 'application/pdf',
    helper: 'Enviar slides ou roteiro da aula. Prefira texto nativo para acelerar o processo.'
  },
  {
    id: 'audio',
    title: 'Áudio da aula',
    endpoint: '/gerar-do-audio/',
    accept: 'audio/*',
    helper: 'Gravações claras com um único orador entregam transcrições mais precisas.'
  },
  {
    id: 'youtube',
    title: 'Link do YouTube',
    endpoint: '/gerar-do-youtube/',
    accept: null,
    helper: 'Informe o link e o modelo tentará inferir o contexto (em versão BETA).'
  }
]

const inferContexto = (resumo) => {
  if (!resumo?.length) {
    return 'Aguardando material'
  }

  const text = resumo.join(' ').toLowerCase()
  const palavrasChave = {
    'Biologia • Mitose': ['mitose', 'citocinese', 'méiose', 'célula'],
    'Física • Ondulatória': ['onda', 'freqüência', 'amplitude', 'interferência'],
    'História • Revoluções': ['revolução', 'iluminismo', 'burguesia', 'absolutismo'],
    'Matemática • Cálculo': ['limite', 'derivada', 'integral', 'função'],
    'Química • Reações': ['mol', 'átomo', 'reação', 'equação']
  }

  const encontrado = Object.keys(palavrasChave).find((contexto) =>
    palavrasChave[contexto].some((termo) => text.includes(termo))
  )

  return encontrado || 'Contexto detectado automaticamente'
}

function App() {
  const [captureStatus, setCaptureStatus] = useState({})
  const [detectedContext, setDetectedContext] = useState('Aguardando material')
  const [summaryCards, setSummaryCards] = useState([])
  const [quizCards, setQuizCards] = useState([])
  const [summaryInput, setSummaryInput] = useState('')
  const [priorityIndices, setPriorityIndices] = useState([])
  const [captureLogs, setCaptureLogs] = useState([])
  const [analytics, setAnalytics] = useState(null)
  const [reinforcementResponse, setReinforcementResponse] = useState(null)
  const [duelScore, setDuelScore] = useState({ you: 0, peer: 0 })
  const [flashIndex, setFlashIndex] = useState(0)

  const flashcards = useMemo(
    () =>
      summaryCards.map((texto, index) => ({
        question: texto,
        difficulty: priorityIndices.includes(index) ? 'Alta' : 'Média'
      })),
    [summaryCards, priorityIndices]
  )

  const spacedReviews = useMemo(() => {
    const base = new Date()
    const intervals = [1, 7, 30]
    return intervals.map((dias) => {
      const date = new Date(base.getTime())
      date.setDate(base.getDate() + dias)
      return {
        label: `Revisar em ${dias} ${dias === 1 ? 'dia' : 'dias'}`,
        date: date.toLocaleDateString('pt-BR'),
        status: dias === 1 ? 'Urgente' : dias === 7 ? 'Planejado' : 'Longo prazo'
      }
    })
  }, [summaryCards.length])

  useEffect(() => {
    const fetchAnalytics = async () => {
      try {
        const response = await fetch(`${API_BASE}/analytics/termometro/`)
        if (!response.ok) throw new Error('Erro ao buscar analytics')
        const data = await response.json()
        setAnalytics(data)
      } catch (error) {
        setAnalytics({ topic: 'Sem dados', correctRate: 0, error: error.message })
      }
    }

    fetchAnalytics()
  }, [])

  const handleUpload = async (config, fileOrLink) => {
    setCaptureStatus((prev) => ({ ...prev, [config.id]: 'loading' }))
    try {
      let response
      if (config.id === 'youtube') {
        response = await fetch(`${API_BASE}${config.endpoint}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ link: fileOrLink })
        })
      } else {
        const formData = new FormData()
        formData.append('arquivo', fileOrLink)
        response = await fetch(`${API_BASE}${config.endpoint}`, {
          method: 'POST',
          body: formData
        })
      }

      if (!response.ok) {
        throw new Error('Falha no processamento')
      }

      const data = await response.json()
      setSummaryCards(data.resumo || [])
      setQuizCards(data.quiz || [])
      setDetectedContext(data.contexto || inferContexto(data.resumo))
      setCaptureLogs((prev) => [
        {
          id: Date.now(),
          label: `${config.title} processado`,
          detail: data.contexto || data.resumo?.[0] || 'Sem informação'
        },
        ...prev
      ])
      setCaptureStatus((prev) => ({ ...prev, [config.id]: 'success' }))
    } catch (error) {
      setCaptureStatus((prev) => ({ ...prev, [config.id]: 'error' }))
      setCaptureLogs((prev) => [
        {
          id: Date.now(),
          label: `${config.title} erro`,
          detail: error.message
        },
        ...prev
      ])
    }
  }

  const handleSummaryChange = (index, value) => {
    setSummaryCards((prev) => {
      const updated = [...prev]
      updated[index] = value
      return updated
    })
  }

  const addSummaryNote = () => {
    if (!summaryInput.trim()) return
    setSummaryCards((prev) => [...prev, summaryInput.trim()])
    setSummaryInput('')
  }

  const togglePriority = async (index) => {
    setPriorityIndices((prev) => {
      const already = prev.includes(index)
      const updated = already ? prev.filter((item) => item !== index) : [...prev, index]
      return updated
    })

    const topic = summaryCards[index] || 'Ponto destaque'
    const isHighlighted = priorityIndices.includes(index)
    await fetch(`${API_BASE}/prioridades/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        topic,
        priority: isHighlighted ? 'media' : 'alta'
      })
    })
  }

  const updateQuizField = (index, field, value) => {
    setQuizCards((prev) => {
      const updated = [...prev]
      const target = { ...updated[index] }
      if (field === 'alternativas') {
        target.alternativas = value.split('|')
      } else {
        target[field] = value
      }
      updated[index] = target
      return updated
    })
  }

  const handleDuel = () => {
    const youScored = duelScore.you + (Math.random() > 0.4 ? 1 : 0)
    const peerScored = duelScore.peer + (Math.random() > 0.5 ? 1 : 0)
    setDuelScore({ you: youScored, peer: peerScored })
    setCaptureLogs((prev) => [
      {
        id: Date.now(),
        label: 'Duelo iniciado',
        detail: `Você: ${youScored} | Turma: ${peerScored}`
      },
      ...prev
    ])
  }

  const handleFlashAction = (known) => {
    if (!flashcards.length) return
    setCaptureLogs((prev) => [
      {
        id: Date.now(),
        label: known ? 'Flashcard dominado' : 'Flashcard revisitado',
        detail: flashcards[flashIndex].question
      },
      ...prev
    ])
    setFlashIndex((prev) => (prev + 1) % flashcards.length)
  }

  const handleGenerateReinforcement = async (topic) => {
    setReinforcementResponse('loading')
    try {
      const response = await fetch(`${API_BASE}/analytics/gerar-reforco/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ topic })
      })
      if (!response.ok) throw new Error('Erro ao criar reforço')
      const data = await response.json()
      setReinforcementResponse(data)
    } catch (error) {
      setReinforcementResponse({ error: error.message })
    }
  }

  const currentFlashcard = flashcards[flashIndex] || null

  return (
    <div className="app-shell">
      <header className="app-hero">
        <p className="eyebrow">Motor Educacional</p>
        <h1>Captação inteligente, curadoria do professor e revisão gamificada.</h1>
        <p>
          Transformamos fotos, PDFs, áudio ou links em resumos editáveis, quizzes e decks
          prontos para os alunos. Sem perder controle do professor.
        </p>
        <div className="context-chip">{detectedContext}</div>
      </header>

      <main>
        <section className="capture-grid" id="captacoes">
          <header>
            <h2>Módulo de Captação Inteligente</h2>
            <p>Multimodalidade: envie o material, o resto é cloud e IA.</p>
          </header>
          <div className="capture-cards">
            {uploadConfigs.map((config) => (
              <article key={config.id} className="capture-card">
                <h3>{config.title}</h3>
                <p>{config.helper}</p>
                <form
                  onSubmit={(event) => {
                    event.preventDefault()
                    if (config.id === 'youtube') {
                      const link = event.currentTarget.elements.link?.value
                      if (link) handleUpload(config, link)
                      return
                    }
                    const file = event.currentTarget.elements.archivo?.files?.[0]
                    if (file) handleUpload(config, file)
                  }}
                >
                  {config.id === 'youtube' ? (
                    <input name="link" type="url" placeholder="https://youtube.com/watch?v=..." required />
                  ) : (
                    <input name="archivo" type="file" accept={config.accept ?? '*/*'} required />
                  )}
                  <button type="submit" className="action primary">
                    Processar
                  </button>
                </form>
                <p className="status-text">{captureStatus[config.id] || 'Pronto para envio'}</p>
              </article>
            ))}
          </div>
        </section>

        <section className="editor-panel">
          <header>
            <h2>Estúdio de Edição do Professor</h2>
            <p>Você aprova o conteúdo antes de liberar para a turma.</p>
          </header>
          <div className="editor-grid">
            <article className="editor-card">
              <h3>Resumo editável</h3>
              <div className="summary-list">
                {summaryCards.map((item, index) => (
                  <div key={index} className="summary-item">
                    <textarea
                      value={item}
                      onChange={(event) => handleSummaryChange(index, event.target.value)}
                      rows={2}
                    />
                    <div className="summary-actions">
                      <button type="button" onClick={() => togglePriority(index)}>
                        {priorityIndices.includes(index) ? 'Remover destaque' : 'Marcar como destaque'}
                      </button>
                    </div>
                  </div>
                ))}
                <div className="add-summary">
                  <input
                    value={summaryInput}
                    onChange={(event) => setSummaryInput(event.target.value)}
                    placeholder="Adicionar anotação manual"
                  />
                  <button type="button" onClick={addSummaryNote}>
                    Adicionar
                  </button>
                </div>
              </div>
            </article>
            <article className="editor-card">
              <h3>Quizzes & flashcards</h3>
              {quizCards.map((quiz, index) => (
                <div key={index} className="quiz-item">
                  <label>
                    Pergunta
                    <input
                      value={quiz.pergunta}
                      onChange={(event) => updateQuizField(index, 'pergunta', event.target.value)}
                    />
                  </label>
                  <label>
                    Alternativas (sep. por | )
                    <input
                      value={quiz.alternativas?.join('|') || ''}
                      onChange={(event) => updateQuizField(index, 'alternativas', event.target.value)}
                    />
                  </label>
                  <label>
                    Resposta correta
                    <input
                      value={quiz.resposta_correta}
                      onChange={(event) => updateQuizField(index, 'resposta_correta', event.target.value)}
                    />
                  </label>
                </div>
              ))}
              {!quizCards.length && <p className="muted">Geraremos quizzes assim que você subir o material.</p>}
            </article>
          </div>
        </section>

        <section className="student-section">
          <header>
            <h2>Experiência de Revisão do Aluno</h2>
            <p>Cards coloridos, mini-games e repetição espaçada tornam tudo viciante.</p>
          </header>
          <div className="student-grid">
            <article className="student-card">
              <h3>Cards didáticos</h3>
              <div className="card-shelf">
                {summaryCards.map((texto, index) => (
                  <div key={index} className={`card ${priorityIndices.includes(index) ? 'highlight' : ''}`}>
                    <p>{texto}</p>
                    {priorityIndices.includes(index) && <span className="badge">Vai cair</span>}
                  </div>
                ))}
                {!summaryCards.length && <p className="muted">Nenhum card ainda.</p>}
              </div>
            </article>
            <article className="student-card">
              <h3>Duelo de quizzes</h3>
              <div className="duel-status">
                <span>Você: {duelScore.you}</span>
                <span>Turma: {duelScore.peer}</span>
              </div>
              <button type="button" className="action secondary" onClick={handleDuel}>
                Desafiar agora
              </button>
            </article>
            <article className="student-card">
              <h3>Flashcards swipe</h3>
              {currentFlashcard ? (
                <>
                  <p>{currentFlashcard.question}</p>
                  <div className="flash-actions">
                    <button type="button" onClick={() => handleFlashAction(false)}>
                      Estudar mais
                    </button>
                    <button type="button" onClick={() => handleFlashAction(true)}>
                      Sei isso
                    </button>
                  </div>
                  <p className="muted">Dificuldade: {currentFlashcard.difficulty}</p>
                </>
              ) : (
                <p className="muted">Adicione um resumo para gerar flashcards.</p>
              )}
            </article>
          </div>
          <div className="repetition-box">
            {spacedReviews.map((item) => (
              <div key={item.label} className="repetition-card">
                <h4>{item.label}</h4>
                <p>{item.date}</p>
                <span>{item.status}</span>
              </div>
            ))}
          </div>
        </section>

        <section className="analytics-section">
          <header>
            <h2>Analytics e termômetro de aprendizagem</h2>
            <p>Acompanhe o desempenho rápido e gere reforços com um clique.</p>
          </header>
          <div className="analytics-grid">
            <article className="analytics-card">
              <h3>Termômetro</h3>
              <p>
                {analytics
                  ? `Erro em '${analytics.topic}': ${analytics.incorrectShare ?? 0}%`
                  : 'Sem dados por enquanto'}
              </p>
              <div className="thermometer">
                <div
                  className="thermometer-fill"
                  style={{ width: `${Math.min((analytics?.correctRate ?? 0) * 100, 100)}%` }}
                />
              </div>
            </article>
            <article className="analytics-card">
              <h3>Ação direta</h3>
              <button
                type="button"
                className="action primary"
                onClick={() => handleGenerateReinforcement(analytics?.topic || 'Conteúdo geral')}
              >
                Gerar reforço
              </button>
              <p className="muted">O reforço terá foco no tópico com maior dificuldade detectada.</p>
              <pre className="reinforcement-output">
                {reinforcementResponse
                  ? reinforcementResponse.error
                    ? reinforcementResponse.error
                    : reinforcementResponse.message
                  : 'Nenhum reforço solicitado ainda.'}
              </pre>
            </article>
            <article className="analytics-card logs">
              <h3>Logs do fluxo</h3>
              <ul>
                {captureLogs.slice(0, 5).map((log) => (
                  <li key={log.id}>
                    <strong>{log.label}</strong>
                    <p>{log.detail}</p>
                  </li>
                ))}
              </ul>
            </article>
          </div>
        </section>
      </main>
    </div>
  )
}

export default App
