import { useState, useRef, useEffect } from 'react'
import axios from 'axios'
import './App.css'

function App() {
  // --- 상태 관리 변수들 ---
  const [esUrl, setEsUrl] = useState("http://localhost:9200")
  const [indexName, setIndexName] = useState("legal_data")
  const [isConnected, setIsConnected] = useState(false)

  const [messages, setMessages] = useState([
    { role: 'assistant', content: '안녕하세요! YK 법률 AI 비서입니다. 무엇을 도와드릴까요?' }
  ])
  const [input, setInput] = useState("")
  const [loading, setLoading] = useState(false)
  const messagesEndRef = useRef(null)

  // 스크롤 자동 내리기
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" })
  }
  useEffect(scrollToBottom, [messages])

  // 1. DB 연결 함수
  const handleConnect = async () => {
    try {
      await axios.post("http://127.0.0.1:8000/api/connect", { url: esUrl })
      setIsConnected(true)
      alert("DB 연결 성공!")
    } catch (e) {
      alert("연결 실패! URL을 확인해주세요.")
    }
  }

  // 2. 색인 실행 함수
  const handleIndexing = async () => {
    if (!isConnected) return alert("먼저 DB를 연결해주세요.")
    const res = await axios.post("http://127.0.0.1:8000/api/index")
    alert(res.data.message)
  }

  // 3. 메시지 전송 함수
  const sendMessage = async () => {
    if (!input.trim()) return
    if (!isConnected) return alert("DB 연결이 필요합니다.")

    const userMsg = { role: 'user', content: input }
    setMessages(prev => [...prev, userMsg])
    setInput("")
    setLoading(true)

    try {
      const res = await axios.post("http://127.0.0.1:8000/api/chat", {
        query: input,
        es_url: esUrl,
        index_name: indexName
      })

      const aiMsg = {
        role: 'assistant',
        content: res.data.answer,
        logs: res.data.logs,
        evidence: res.data.evidence
      }
      setMessages(prev => [...prev, aiMsg])
    } catch (e) {
      setMessages(prev => [...prev, { role: 'assistant', content: "에러가 발생했습니다." }])
    }
    setLoading(false)
  }

  // 엔터키 처리
  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.nativeEvent.isComposing) {
        sendMessage();
    }
  }

  return (
    <div className="container">
      {/* [왼쪽] 사이드바: 설정 영역 */}
      <div className="sidebar">
        <h2>⚙️ 시스템 설정</h2>

        <div className="input-group">
          <label>Elasticsearch URL</label>
          <input value={esUrl} onChange={(e) => setEsUrl(e.target.value)} />
          <button onClick={handleConnect} className={isConnected ? "btn-success" : ""}>
            {isConnected ? "✅ 연결됨" : "🔌 연결하기"}
          </button>
        </div>

        <div className="input-group">
          <label>인덱스 이름 (Target Index)</label>
          <input value={indexName} onChange={(e) => setIndexName(e.target.value)} />
        </div>

        <hr />

        <div className="action-group">
          <h3>📂 데이터 관리</h3>
          <p>법률 문서를 DB에 저장합니다.</p>
          <button onClick={handleIndexing} disabled={!isConnected}>
            🚀 데이터 벡터화 실행
          </button>
        </div>
      </div>

      {/* [오른쪽] 메인: 채팅 영역 */}
      <div className="chat-area">
        <header>
            <h1>⚖️ YK 법률 서면 QA 시스템</h1>
        </header>

        <div className="message-list">
          {messages.map((msg, idx) => (
            <div key={idx} className={`message ${msg.role}`}>
              <div className="bubble">
                {msg.content.split('\n').map((line, i) => <p key={i}>{line}</p>)}
              </div>

              {/* AI 답변일 경우: 로그와 근거 문서 표시 */}
              {msg.logs && (
                <div className="extra-info">
                  <details>
                    <summary>🧠 AI 사고 과정 (Logs)</summary>
                    <div className="log-box">
                      {msg.logs.map((log, i) => <div key={i}>{log}</div>)}
                    </div>
                  </details>

                  {msg.evidence && msg.evidence.length > 0 && (
                    <div className="evidence-box">
                      <h4>📄 참고 문헌</h4>
                      {msg.evidence.map((doc, i) => (
                        <div key={i} className="doc-card">
                            <strong>{doc.title}</strong> (유사도: {doc.score})
                            <p>{doc.content}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}
          {loading && <div className="loading">AI가 답변을 생성 중입니다...</div>}
          <div ref={messagesEndRef} />
        </div>

        <div className="input-area">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="법률 질의를 입력하세요..."
            disabled={loading}
          />
          <button onClick={sendMessage} disabled={loading}>전송</button>
        </div>
      </div>
    </div>
  )
}

export default App