'use client';
import { useState, useRef, useEffect } from 'react';
import { useAuthStore } from '@/lib/store';
import { streamChat } from '@/lib/api';
import ChatMessage from '@/components/chat/ChatMessage';
import ChatInput from '@/components/chat/ChatInput';
import { GraduationCap, RefreshCw } from 'lucide-react';

interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  streaming?: boolean;
}

const WELCOME_MESSAGE = `Bonjour ! Je suis ton tuteur de mathématiques 👋

Je peux t'aider à :
- **Comprendre une notion** : *"Explique-moi les équations du premier degré"*
- **Pratiquer** : *"Donne-moi un exercice sur les fractions"*
- **Reformuler** si tu n'as pas compris : *"Je ne comprends pas, peux-tu expliquer autrement ?"*

Sur quelle notion veux-tu travailler aujourd'hui ?`;

export default function AssistantPage() {
  const { user, conversationId, setConversationId } = useAuthStore();
  const [messages, setMessages] = useState<Message[]>([
    { id: 'welcome', role: 'assistant', content: WELCOME_MESSAGE },
  ]);
  const [loading, setLoading] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const cancelRef = useRef<(() => void) | null>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const handleSend = (message: string) => {
    if (loading) return;

    // Ajouter le message utilisateur
    const userMsg: Message = { id: Date.now().toString(), role: 'user', content: message };
    const assistantMsgId = (Date.now() + 1).toString();
    const assistantMsg: Message = { id: assistantMsgId, role: 'assistant', content: '', streaming: true };

    setMessages((prev) => [...prev, userMsg, assistantMsg]);
    setLoading(true);

    let accumulated = '';

    cancelRef.current = streamChat(
      message,
      conversationId,
      // onChunk
      (chunk) => {
        accumulated += chunk;
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantMsgId ? { ...m, content: accumulated } : m
          )
        );
      },
      // onDone
      () => {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantMsgId ? { ...m, streaming: false } : m
          )
        );
        setLoading(false);
      },
      // onError
      (err) => {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantMsgId
              ? { ...m, content: `❌ Erreur : ${err}`, streaming: false }
              : m
          )
        );
        setLoading(false);
      }
    );
  };

  const handleNewConversation = () => {
    if (cancelRef.current) {
      cancelRef.current();
      cancelRef.current = null;
    }
    setConversationId(null);
    setMessages([{ id: 'welcome', role: 'assistant', content: WELCOME_MESSAGE }]);
    setLoading(false);
  };

  return (
    <div className="flex flex-col h-[calc(100vh-5rem)]">
      {/* Header */}
      <div className="flex items-center justify-between py-4 pb-3">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-2xl bg-violet-600 flex items-center justify-center">
            <GraduationCap className="w-6 h-6 text-slate-950" />
          </div>
          <div>
            <h1 className="font-bold text-slate-900">Assistant Tuteur</h1>
            <p className="text-xs text-slate-500">Mathématiques · Niveau {user?.level || 'collège'}</p>
          </div>
        </div>
        <button
          onClick={handleNewConversation}
          className="flex items-center gap-2 text-sm text-slate-500 hover:text-slate-700 px-3 py-2 rounded-xl hover:bg-slate-100 transition-colors"
        >
          <RefreshCw className="w-4 h-4" />
          Nouvelle conversation
        </button>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto space-y-4 py-2 pr-1">
        {messages.map((msg, idx) => {
          const isLastAssistant =
            idx === messages.length - 1 &&
            msg.role === 'assistant' &&
            msg.id !== 'welcome' &&
            !msg.streaming &&
            !loading;
          return (
            <div key={msg.id} className="space-y-2">
              <ChatMessage
                role={msg.role}
                content={msg.content}
                streaming={msg.streaming}
              />
              {isLastAssistant && (
                <div className="pl-12">
                  <button
                    type="button"
                    onClick={() => handleSend("Je n'ai pas compris, peux-tu reformuler avec une analogie ?")}
                    className="inline-flex items-center gap-1.5 text-xs font-medium text-violet-700 bg-violet-50 hover:bg-violet-100 border border-violet-200 px-3 py-1.5 rounded-full transition-colors"
                  >
                    <RefreshCw className="w-3.5 h-3.5" />
                    Je n'ai pas compris (expliquer autrement)
                  </button>
                </div>
              )}
            </div>
          );
        })}
        {loading && messages[messages.length - 1]?.content === '' && (
          <div className="flex gap-3">
            <div className="w-9 h-9 rounded-full bg-gradient-to-br from-cyan-500 to-violet-600 flex items-center justify-center">
              <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
            </div>
            <div className="chat-bubble-assistant px-4 py-3">
              <div className="flex gap-1 items-center h-5">
                <span className="w-2 h-2 bg-slate-300 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
                <span className="w-2 h-2 bg-slate-300 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
                <span className="w-2 h-2 bg-slate-300 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
              </div>
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input */}
      <div className="pt-4 border-t border-slate-100 mt-2">
        <ChatInput
          onSend={handleSend}
          disabled={loading}
          placeholder="Pose ta question ou demande un exercice..."
        />
      </div>
    </div>
  );
}
