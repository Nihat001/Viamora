import { useEffect, useMemo, useState } from "react";

import { createChatSession, sendChatMessage } from "../../api/chatApi";
import Button from "./Button";

const SUGGESTED_PROMPTS = [
  "Fill the empty days with your suggestions.",
  "Why is Day 1 the most expensive?",
  "Which activities may be affected by rain?",
  "Why was this recommendation scored highly?",
];

function ChatPanel({ trip, onTripUpdated, onMessage }) {
  const [session, setSession] = useState(null);
  const [draft, setDraft] = useState("");
  const [isLoadingSession, setIsLoadingSession] = useState(true);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState("");

  const messages = useMemo(() => session?.messages ?? [], [session]);

  useEffect(() => {
    let isMounted = true;

    async function ensureSession() {
      setError("");
      setIsLoadingSession(true);

      try {
        const response = await createChatSession({
          trip_id: trip.id,
          reuse_existing: true,
        });
        if (isMounted) {
          setSession(response);
        }
      } catch (requestError) {
        if (isMounted) {
          setError(requestError.response?.data?.detail ?? "Failed to start the planner assistant.");
        }
      } finally {
        if (isMounted) {
          setIsLoadingSession(false);
        }
      }
    }

    ensureSession();
    return () => {
      isMounted = false;
    };
  }, [trip.id]);

  async function handleSendMessage(nextMessage = draft) {
    const trimmed = nextMessage.trim();
    if (!trimmed || !session?.id) {
      return;
    }

    setError("");
    setIsSending(true);

    try {
      const response = await sendChatMessage(session.id, trimmed);
      setSession((current) => ({
        ...(current ?? session),
        id: response.session_id,
        trip_id: trip.id,
        messages: [...(current?.messages ?? messages), response.user_message, response.assistant_message],
      }));
      setDraft("");

      if (response.updated_trip) {
        onTripUpdated(response.updated_trip);
      }
      if (response.action_summaries?.length) {
        onMessage(response.action_summaries.join(" "));
      }
    } catch (requestError) {
      setError(requestError.response?.data?.detail ?? "Failed to send the chat message.");
    } finally {
      setIsSending(false);
    }
  }

  function handleSubmit(event) {
    event.preventDefault();
    handleSendMessage();
  }

  return (
    <section className="card chat-panel">
      <div className="section-heading">
        <div>
          <span className="eyebrow">Planner Assistant</span>
          <h2>Ask the trip chatbot</h2>
        </div>
      </div>

      <p className="muted-text">
        Ask grounded trip questions, request explanations, or make planner changes through a controlled assistant.
      </p>

      {error ? <p className="feedback error-text">{error}</p> : null}

      <div className="chat-messages">
        {isLoadingSession ? (
          <p className="muted-text">Starting planner assistant...</p>
        ) : messages.length === 0 ? (
          <div className="chat-empty-state">
            <p className="muted-text">No messages yet. Try one of these grounded planner prompts:</p>
            <div className="chat-suggestion-grid">
              {SUGGESTED_PROMPTS.map((prompt) => (
                <button
                  type="button"
                  className="chat-suggestion"
                  key={prompt}
                  onClick={() => handleSendMessage(prompt)}
                  disabled={isSending || !session}
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((message) => (
            <article
              className={`chat-message chat-message-${message.sender_type}`}
              key={message.id}
            >
              <div className="chat-message-header">
                <strong>{message.sender_type === "assistant" ? "Assistant" : "You"}</strong>
                <span className="muted-text">
                  {new Date(message.created_at).toLocaleTimeString([], {
                    hour: "2-digit",
                    minute: "2-digit",
                  })}
                </span>
              </div>
              <p>{message.content}</p>
            </article>
          ))
        )}
      </div>

      <form className="chat-compose" onSubmit={handleSubmit}>
        <textarea
          rows="3"
          placeholder="Ask about this trip, a day plan, a recommendation, or a replanning suggestion..."
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          disabled={isLoadingSession || isSending || !session}
        />
        <div className="action-row compact-row">
          <Button type="submit" disabled={isLoadingSession || isSending || !session || !draft.trim()}>
            {isSending ? "Working..." : "Send"}
          </Button>
        </div>
      </form>
    </section>
  );
}

export default ChatPanel;
