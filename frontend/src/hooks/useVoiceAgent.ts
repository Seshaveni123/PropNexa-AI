import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { apiClient } from '../services/api';
import { defaultSttProvider, defaultTtsProvider } from '../services/voiceService';
import type {
  LeadContextSchema,
  PropertyItem,
  RetrievedSource,
  TranscriptEntry,
  VoiceHandoffResponse,
  VoiceLifecycleState,
  VoiceMessageResponse,
  VoicePreferences,
} from '../types';

interface RetryableTurn {
  text: string;
  channel: 'voice' | 'text';
  requestId: string;
}

function createRequestId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `turn_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
}

const EMPTY_LEAD_CONTEXT: LeadContextSchema = {
  name: null,
  email: null,
  phone: null,
  company: null,
  company_size: null,
  product_interest: null,
  budget: null,
  requirements: null,
  timeline: null,
  lead_score: null,
  lead_category: null,
  sentiment: null,
  objections: [],
};

export function useVoiceAgent(preferences: VoicePreferences) {
  const [sessionId, setSessionId] = useState<string>(() => `voice_${Date.now()}`);
  const [lifecycleState, setLifecycleState] = useState<VoiceLifecycleState>('idle');
  const [messages, setMessages] = useState<TranscriptEntry[]>([]);
  const [interimTranscript, setInterimTranscript] = useState<string>('');
  const [isMuted, setIsMuted] = useState<boolean>(false);
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const [leadContext, setLeadContext] = useState<LeadContextSchema>(EMPTY_LEAD_CONTEXT);
  const [sources, setSources] = useState<RetrievedSource[]>([]);
  const [embeddedProperties, setEmbeddedProperties] = useState<PropertyItem[]>([]);
  const [handoffInfo, setHandoffInfo] = useState<VoiceHandoffResponse | null>(null);
  const [durationSeconds, setDurationSeconds] = useState<number>(0);
  const [retryableTurn, setRetryableTurn] = useState<RetryableTurn | null>(null);

  // Active status guards & timers
  const inFlightRef = useRef<boolean>(false);
  const isMutedRef = useRef<boolean>(false);
  const lifecycleRef = useRef<VoiceLifecycleState>('idle');
  const sessionIdRef = useRef<string>(sessionId);
  const durationTimerRef = useRef<number | null>(null);
  const speakingRef = useRef<boolean>(false);

  useEffect(() => {
    sessionIdRef.current = sessionId;
  }, [sessionId]);

  useEffect(() => {
    isMutedRef.current = isMuted;
  }, [isMuted]);

  useEffect(() => {
    lifecycleRef.current = lifecycleState;
  }, [lifecycleState]);

  // Duration timer
  useEffect(() => {
    if (
      lifecycleState === 'listening' ||
      lifecycleState === 'processing' ||
      lifecycleState === 'speaking' ||
      lifecycleState === 'interrupted'
    ) {
      if (!durationTimerRef.current) {
        durationTimerRef.current = window.setInterval(() => {
          setDurationSeconds((prev) => prev + 1);
        }, 1000);
      }
    } else {
      if (durationTimerRef.current) {
        clearInterval(durationTimerRef.current);
        durationTimerRef.current = null;
      }
    }
    return () => {
      if (durationTimerRef.current) {
        clearInterval(durationTimerRef.current);
        durationTimerRef.current = null;
      }
    };
  }, [lifecycleState]);

  const speechSupport = useMemo(
    () => ({
      sttSupported: defaultSttProvider.isSupported(),
      ttsSupported: defaultTtsProvider.isSupported(),
    }),
    []
  );

  const stopSpeaking = useCallback(() => {
    speakingRef.current = false;
    defaultTtsProvider.stop();
  }, []);

  const speakText = useCallback(
    (text: string) => {
      if (!speechSupport.ttsSupported || isMutedRef.current) {
        setLifecycleState('listening');
        return;
      }

      speakingRef.current = true;
      setLifecycleState('speaking');

      defaultTtsProvider.speak(text, {
        rate: preferences.speechRate,
        voiceURI: preferences.selectedVoiceURI,
        onStart: () => {
          speakingRef.current = true;
          setLifecycleState('speaking');
        },
        onEnd: () => {
          speakingRef.current = false;
          if (lifecycleRef.current !== 'completed') {
            setLifecycleState('listening');
            // Auto-resume listening for continuous natural conversation
            if (!isMutedRef.current) {
              void resumeListening();
            }
          }
        },
        onError: () => {
          speakingRef.current = false;
          if (lifecycleRef.current !== 'completed') {
            setLifecycleState('listening');
          }
        },
      });
    },
    [preferences.selectedVoiceURI, preferences.speechRate, speechSupport.ttsSupported]
  );

  const interrupt = useCallback(() => {
    if (speakingRef.current || lifecycleRef.current === 'speaking') {
      stopSpeaking();
      setLifecycleState('interrupted');
      setTimeout(() => {
        if (lifecycleRef.current !== 'completed') {
          setLifecycleState('listening');
          void resumeListening();
        }
      }, 300);
    }
  }, [stopSpeaking]);

  const resumeListening = useCallback(async () => {
    if (!speechSupport.sttSupported || isMutedRef.current) return;
    if (lifecycleRef.current === 'completed' || lifecycleRef.current === 'processing') return;

    defaultSttProvider.stop();
    setLifecycleState('listening');

    defaultSttProvider.start(preferences.recognitionLang, {
      onInterimResult: (interim) => {
        // If user starts speaking while assistant was speaking -> trigger interrupt
        if (speakingRef.current) {
          interrupt();
        }
        setInterimTranscript(interim);
      },
      onFinalResult: (finalText) => {
        if (speakingRef.current) {
          interrupt();
        }
        setInterimTranscript('');
        defaultSttProvider.stop();
        void sendMessage(finalText, 'voice');
      },
      onError: (errMsg) => {
        // Silently recover on empty speech timeouts
        if (errMsg && !errMsg.includes('no-speech') && !errMsg.includes('aborted')) {
          setVoiceError(errMsg);
        }
      },
      onEnd: () => {
        // If still in listening state and not completed -> restart continuous recognition
        if (lifecycleRef.current === 'listening' && !isMutedRef.current) {
          setTimeout(() => {
            if (lifecycleRef.current === 'listening' && !isMutedRef.current) {
              void resumeListening();
            }
          }, 300);
        }
      },
    });
  }, [interrupt, preferences.recognitionLang, speechSupport.sttSupported]);

  const sendMessage = useCallback(
    async (
      rawText: string,
      channel: 'voice' | 'text' = 'voice',
      existingRequestId?: string,
      addUserMessage = true
    ) => {
      const trimmed = rawText.trim();
      if (!trimmed || inFlightRef.current) return;

      inFlightRef.current = true;
      setLifecycleState('processing');
      setVoiceError(null);
      setRetryableTurn(null);
      setInterimTranscript('');
      stopSpeaking();

      const now = Date.now();
      if (addUserMessage) {
        setMessages((prev) => [
          ...prev,
          {
            id: `msg_${now}_u`,
            role: 'user',
            speaker_name: 'Buyer',
            content: trimmed,
            timestamp: new Date().toLocaleTimeString(),
          },
        ]);
      }

      const requestId = existingRequestId || createRequestId();

      try {
        const data: VoiceMessageResponse = await apiClient.sendVoiceMessage(
          sessionIdRef.current,
          {
            message: trimmed,
            speaker_name: 'Buyer',
            request_id: requestId,
          }
        );

        setMessages((prev) => [
          ...prev,
          {
            id: `msg_${Date.now()}_a`,
            role: 'assistant',
            speaker_name: 'PropNexa AI',
            content: data.reply,
            timestamp: new Date().toLocaleTimeString(),
            toolsUsed: data.tools_used,
            embeddedProperties: data.embedded_properties,
          },
        ]);

        if (data.lead_context) {
          setLeadContext(data.lead_context);
        }
        if (Array.isArray(data.retrieved_sources)) {
          setSources(data.retrieved_sources);
        }
        if (Array.isArray(data.embedded_properties) && data.embedded_properties.length > 0) {
          setEmbeddedProperties((prev) => {
            const seen = new Set(prev.map((p) => p.id));
            const merged = [...prev];
            for (const p of data.embedded_properties) {
              if (!seen.has(p.id)) {
                seen.add(p.id);
                merged.push(p);
              }
            }
            return merged;
          });
        }

        // Play spoken response if autoSpeak is enabled
        if (preferences.autoSpeak && data.reply && !isMutedRef.current) {
          speakText(data.reply);
        } else {
          setLifecycleState('listening');
          void resumeListening();
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Voice request failed.';
        setRetryableTurn({ text: trimmed, channel, requestId });
        setMessages((prev) => [
          ...prev,
          {
            id: `msg_${Date.now()}_err`,
            role: 'error',
            content: `AI speech response unavailable: ${message}`,
            timestamp: new Date().toLocaleTimeString(),
          },
        ]);
        setLifecycleState('error');
        setVoiceError(message);
      } finally {
        inFlightRef.current = false;
      }
    },
    [preferences.autoSpeak, resumeListening, speakText, stopSpeaking]
  );

  const startConversation = useCallback(async () => {
    setVoiceError(null);
    setLifecycleState('connecting');

    try {
      if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        stream.getTracks().forEach((track) => track.stop());
      }
    } catch {
      setVoiceError('Microphone access was denied. Please allow microphone access in your browser.');
      setLifecycleState('error');
      return;
    }

    try {
      const newSessionId = `voice_${Date.now()}`;
      setSessionId(newSessionId);
      sessionIdRef.current = newSessionId;
      setDurationSeconds(0);
      setMessages([]);
      setSources([]);
      setEmbeddedProperties([]);
      setHandoffInfo(null);
      setLeadContext(EMPTY_LEAD_CONTEXT);

      await apiClient.createVoiceSession({ session_id: newSessionId });

      setLifecycleState('listening');
      void resumeListening();
    } catch (err) {
      setVoiceError(err instanceof Error ? err.message : 'Unable to initialize voice session.');
      setLifecycleState('error');
    }
  }, [resumeListening]);

  const endConversation = useCallback(async () => {
    stopSpeaking();
    defaultSttProvider.stop();
    setLifecycleState('completed');

    try {
      await apiClient.completeVoiceSession(sessionIdRef.current, durationSeconds);
    } catch {
      // Session save is best effort on client disconnect
    }
  }, [durationSeconds, stopSpeaking]);

  const toggleMute = useCallback(() => {
    setIsMuted((prev) => {
      const next = !prev;
      if (next) {
        stopSpeaking();
        defaultSttProvider.stop();
        if (lifecycleRef.current === 'listening' || lifecycleRef.current === 'speaking') {
          setLifecycleState('idle');
        }
      } else {
        if (lifecycleRef.current !== 'completed') {
          setLifecycleState('listening');
          void resumeListening();
        }
      }
      return next;
    });
  }, [resumeListening, stopSpeaking]);

  const requestHandoff = useCallback(
    async (reason: string, notes?: string) => {
      try {
        const resp = await apiClient.requestVoiceHandoff(sessionIdRef.current, {
          reason,
          notes,
        });
        setHandoffInfo(resp);
        setMessages((prev) => [
          ...prev,
          {
            id: `msg_${Date.now()}_handoff`,
            role: 'representative',
            speaker_name: resp.assigned_rep_name || 'Sales Representative',
            content: `🤝 **Handoff Notice:** ${resp.message}`,
            timestamp: new Date().toLocaleTimeString(),
          },
        ]);
      } catch (err) {
        setVoiceError(err instanceof Error ? err.message : 'Unable to request representative handoff.');
      }
    },
    []
  );

  const retryLastMessage = useCallback(() => {
    if (!retryableTurn || inFlightRef.current) return;
    void sendMessage(retryableTurn.text, retryableTurn.channel, retryableTurn.requestId, false);
  }, [retryableTurn, sendMessage]);

  useEffect(() => {
    return () => {
      defaultSttProvider.stop();
      defaultTtsProvider.stop();
      if (durationTimerRef.current) {
        clearInterval(durationTimerRef.current);
      }
    };
  }, []);

  return {
    sessionId,
    lifecycleState,
    messages,
    interimTranscript,
    isMuted,
    durationSeconds,
    voiceError,
    leadContext,
    sources,
    embeddedProperties,
    handoffInfo,
    canRetryLastMessage: retryableTurn !== null,
    speechSupport,
    startConversation,
    endConversation,
    toggleMute,
    interrupt,
    requestHandoff,
    sendMessage,
    retryLastMessage,
    speakText,
    stopSpeaking,
  };
}
