import { Ionicons } from '@expo/vector-icons';
import { useEffect, useRef, useState } from 'react';
import {
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';

import { AppScreen } from '@/src/components/AppScreen';
import { BrandMark } from '@/src/components/BrandMark';
import { createChatReply } from '@/src/services/chat';
import { palette, radii, spacing, typography } from '@/src/theme/tokens';
import type { ChatMessage } from '@/src/types/research';

type ChatScreenProps = {
  context?: string;
  replyToMessage?: (question: string) => Promise<ChatMessage>;
};

const starterMessage: ChatMessage = {
  id: 'assistant-welcome',
  role: 'assistant',
  content: '你好，我是合润研究助手。这里保留无登录、离线样本的演示边界，但提问会尽量围绕你当前关心的线索继续展开。',
  createdAt: '2026-08-19T08:00:00+08:00',
};

const defaultSuggestedQuestions = [
  '半导体库存处于什么位置？',
  '信用扩张有哪些验证指标？',
  '总结本周消费观点',
  '今天市场最需要盯的验证信号是什么？',
];

const contextualSuggestedQuestions = [
  '影响哪些持仓？',
  '支持这条判断的证据是什么？',
  '什么信号会证伪这条判断？',
  '和昨日相比变化在哪里？',
];

export function ChatScreen({ context, replyToMessage = createChatReply }: ChatScreenProps) {
  const [input, setInput] = useState('');
  const [messages, setMessages] = useState<ChatMessage[]>([starterMessage]);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState('');
  const [activeContext, setActiveContext] = useState(context?.trim() ?? '');
  const scrollRef = useRef<ScrollView>(null);
  const hasOnlyStarter = messages.length === 1;
  const suggestionQuestions = activeContext ? contextualSuggestedQuestions : defaultSuggestedQuestions;
  const contextHeadline = activeContext.split('\n')[0];

  useEffect(() => {
    setActiveContext(context?.trim() ?? '');
  }, [context]);

  async function submitMessage() {
    const question = input.trim();

    if (!question || isSending) {
      return;
    }

    const userMessage: ChatMessage = {
      id: `user-${Date.now()}`,
      role: 'user',
      content: question,
      createdAt: new Date().toISOString(),
      status: 'sent',
    };

    setMessages((current) => [...current, userMessage]);
    setInput('');
    setError('');
    setIsSending(true);

    try {
      const contextualQuestion = activeContext
        ? `研究上下文：${activeContext}\n用户追问：${question}`
        : question;
      const reply = await replyToMessage(contextualQuestion);
      setMessages((current) => [...current, reply]);
    } catch {
      setError('暂时无法生成回答，请稍后重试。');
    } finally {
      setIsSending(false);
    }
  }

  return (
    <AppScreen contentContainerStyle={styles.screen} scroll={false}>
      <KeyboardAvoidingView
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
        keyboardVerticalOffset={76}
        style={styles.keyboardView}>
        <View style={styles.header}>
          <BrandMark />
          <View style={styles.securityState}>
            <View style={styles.securityDot} />
            <Text style={styles.securityText}>离线研究样本</Text>
          </View>
        </View>

        <View style={styles.titleBlock}>
          <Text style={styles.eyebrow}>CONTEXTUAL COPILOT</Text>
          <Text style={styles.title}>研究助手</Text>
          <Text style={styles.subtitle}>
            {activeContext
              ? '当前问题会围绕已选线索继续拆解，适合快速判断组合影响、证据与证伪条件。'
              : '基于内置样本演示研究问答与来源引用，适合快速试跑今日问题。'}
          </Text>
        </View>

        {activeContext ? (
          <View style={styles.contextCard}>
            <View style={styles.contextHeader}>
              <View>
                <Text style={styles.contextLabel}>当前上下文</Text>
                <Text numberOfLines={2} style={styles.contextValue}>
                  {contextHeadline}
                </Text>
              </View>
              <Pressable
                accessibilityLabel="清除上下文"
                onPress={() => setActiveContext('')}
                style={({ pressed }) => [styles.contextClearButton, pressed && styles.pressed]}>
                <Text style={styles.contextClearText}>清除</Text>
              </Pressable>
            </View>
            <Text style={styles.contextHint}>建议先判断组合受影响的持仓、支持与反对证据，再看证伪条件。</Text>
          </View>
        ) : null}

        <ScrollView
          contentContainerStyle={styles.messages}
          onContentSizeChange={() => scrollRef.current?.scrollToEnd({ animated: true })}
          ref={scrollRef}
          showsVerticalScrollIndicator={false}>
          {messages.map((message) => (
            <View
              key={message.id}
              style={[styles.messageRow, message.role === 'user' && styles.userMessageRow]}>
              {message.role === 'assistant' ? (
                <View style={styles.assistantMark}>
                  <Text style={styles.assistantMarkText}>衡</Text>
                </View>
              ) : null}
              <View
                style={[
                  styles.messageBody,
                  message.role === 'user' ? styles.userMessage : styles.assistantMessage,
                ]}>
                <Text
                  style={[
                    styles.messageText,
                    message.role === 'user' && styles.userMessageText,
                  ]}>
                  {message.content}
                </Text>
                {message.citations?.length ? (
                  <View style={styles.citations}>
                    <Text style={styles.citationLabel}>引用资料</Text>
                    {message.citations.map((citation) => (
                      <View key={`${message.id}-${citation.reportId}`} style={styles.citationRow}>
                        <Ionicons color={palette.gold} name="document-text-outline" size={14} />
                        <View style={styles.citationCopy}>
                          <Text style={styles.citationTitle}>{citation.title}</Text>
                          <Text style={styles.citationSection}>{citation.section}</Text>
                        </View>
                      </View>
                    ))}
                  </View>
                ) : null}
              </View>
            </View>
          ))}
          {isSending ? (
            <View style={styles.thinkingRow}>
              <View style={styles.thinkingDot} />
              <Text style={styles.thinkingText}>正在检索内置样本…</Text>
            </View>
          ) : null}
          {error ? <Text style={styles.errorText}>{error}</Text> : null}
        </ScrollView>

        {hasOnlyStarter ? (
          <ScrollView
            contentContainerStyle={styles.suggestions}
            horizontal
            style={styles.suggestionsScroller}
            showsHorizontalScrollIndicator={false}>
            {suggestionQuestions.map((question) => (
              <Pressable
                key={question}
                onPress={() => setInput(question)}
                style={({ pressed }) => [styles.suggestion, pressed && styles.pressed]}>
                <Text style={styles.suggestionText}>{question}</Text>
              </Pressable>
            ))}
          </ScrollView>
        ) : null}

        <View style={styles.composer}>
          <TextInput
            accessibilityLabel="研究问题"
            editable={!isSending}
            multiline
            onChangeText={setInput}
            onSubmitEditing={() => void submitMessage()}
            placeholder={activeContext ? '围绕当前上下文继续追问…' : '询问研报、行业或组合观点…'}
            placeholderTextColor={palette.muted}
            returnKeyType="send"
            style={styles.input}
            value={input}
          />
          <Pressable
            accessibilityLabel="发送消息"
            accessibilityRole="button"
            disabled={!input.trim() || isSending}
            onPress={() => void submitMessage()}
            style={({ pressed }) => [
              styles.sendButton,
              (!input.trim() || isSending) && styles.sendButtonDisabled,
              pressed && styles.pressed,
            ]}>
            <Ionicons color={palette.ink} name="arrow-up" size={19} />
          </Pressable>
        </View>
        <Text style={styles.disclaimer}>本地预置内容仅供产品演示，不构成投资建议</Text>
      </KeyboardAvoidingView>
    </AppScreen>
  );
}

const styles = StyleSheet.create({
  assistantMark: { alignItems: 'center', backgroundColor: '#EAF4F1', borderColor: '#C4D9D3', borderRadius: radii.pill, borderWidth: 1, height: 28, justifyContent: 'center', marginTop: 2, width: 28 },
  assistantMarkText: { color: palette.gold, fontSize: 11, fontWeight: '700' },
  assistantMessage: { backgroundColor: palette.white, borderColor: '#DCE7E3', borderRadius: radii.md, borderWidth: 1, paddingHorizontal: spacing.lg, paddingVertical: spacing.md },
  citationCopy: { flex: 1 },
  citationLabel: { color: palette.muted, fontSize: typography.micro, fontWeight: '700', letterSpacing: 1, marginBottom: spacing.sm },
  citationRow: { alignItems: 'flex-start', borderTopColor: palette.line, borderTopWidth: 1, flexDirection: 'row', gap: spacing.sm, paddingTop: spacing.md },
  citationSection: { color: palette.muted, fontSize: typography.micro, marginTop: 3 },
  citationTitle: { color: palette.goldSoft, fontSize: 12, lineHeight: 17 },
  citations: { marginTop: spacing.lg },
  composer: { alignItems: 'flex-end', backgroundColor: palette.white, borderColor: palette.line, borderRadius: radii.lg, borderWidth: 1, flexDirection: 'row', gap: spacing.sm, marginHorizontal: spacing.xl, padding: spacing.sm },
  contextCard: { backgroundColor: '#F3FAF7', borderColor: '#D7E9E2', borderRadius: radii.lg, borderWidth: 1, marginHorizontal: spacing.xl, marginTop: spacing.lg, paddingHorizontal: spacing.lg, paddingVertical: spacing.lg },
  contextClearButton: { alignItems: 'center', alignSelf: 'flex-start', backgroundColor: palette.white, borderColor: '#CFE1DB', borderRadius: radii.pill, borderWidth: 1, paddingHorizontal: spacing.md, paddingVertical: spacing.sm },
  contextClearText: { color: palette.gold, fontSize: 12, fontWeight: '700' },
  contextHeader: { alignItems: 'flex-start', flexDirection: 'row', gap: spacing.md, justifyContent: 'space-between' },
  contextHint: { color: palette.mist, fontSize: 12, lineHeight: 18, marginTop: spacing.md },
  contextLabel: { color: palette.gold, fontSize: typography.micro, fontWeight: '700', letterSpacing: 1.2, marginBottom: 6 },
  contextValue: { color: palette.paper, flexShrink: 1, fontSize: 15, fontWeight: '700', lineHeight: 21, maxWidth: 240 },
  disclaimer: { color: palette.muted, fontSize: 9, marginBottom: spacing.sm, marginTop: spacing.sm, textAlign: 'center' },
  errorText: { color: palette.negative, fontSize: 12, marginLeft: 40 },
  eyebrow: { color: palette.gold, fontSize: typography.micro, fontWeight: '700', letterSpacing: 1.5 },
  header: { alignItems: 'center', flexDirection: 'row', justifyContent: 'space-between', paddingHorizontal: spacing.xl, paddingTop: spacing.sm },
  input: { color: palette.paper, flex: 1, fontSize: 14, lineHeight: 20, maxHeight: 100, minHeight: 40, paddingHorizontal: spacing.sm, paddingTop: 10 },
  keyboardView: { flex: 1 },
  messageBody: { flexShrink: 1, maxWidth: '86%' },
  messageRow: { alignItems: 'flex-start', flexDirection: 'row', gap: spacing.md },
  messages: { flexGrow: 1, gap: spacing.xl, paddingBottom: spacing.lg, paddingHorizontal: spacing.xl, paddingTop: spacing.xl },
  messageText: { color: palette.paper, fontSize: 14, lineHeight: 23 },
  pressed: { opacity: 0.65 },
  screen: { paddingHorizontal: 0 },
  securityDot: { backgroundColor: palette.positive, borderRadius: radii.pill, height: 6, width: 6 },
  securityState: { alignItems: 'center', flexDirection: 'row', gap: 6 },
  securityText: { color: palette.muted, fontSize: typography.micro },
  sendButton: { alignItems: 'center', backgroundColor: palette.gold, borderRadius: radii.pill, height: 40, justifyContent: 'center', width: 40 },
  sendButtonDisabled: { opacity: 0.35 },
  suggestion: { backgroundColor: '#F8FBFA', borderColor: palette.line, borderRadius: radii.pill, borderWidth: 1, paddingHorizontal: spacing.lg, paddingVertical: spacing.md },
  suggestions: { alignItems: 'center', gap: spacing.sm, paddingHorizontal: spacing.xl },
  suggestionsScroller: { flexGrow: 0, height: 52, marginBottom: spacing.sm },
  suggestionText: { color: palette.paper, fontSize: 12, fontWeight: '600' },
  subtitle: { color: palette.mist, fontSize: 13, marginTop: spacing.sm },
  thinkingDot: { backgroundColor: palette.gold, borderRadius: radii.pill, height: 6, width: 6 },
  thinkingRow: { alignItems: 'center', flexDirection: 'row', gap: spacing.sm, marginLeft: 40 },
  thinkingText: { color: palette.muted, fontSize: 12 },
  title: { color: palette.paper, fontSize: typography.title, fontWeight: '700', marginTop: spacing.sm },
  titleBlock: { borderBottomColor: palette.line, borderBottomWidth: 1, marginTop: spacing.xxl, paddingBottom: spacing.xl, paddingHorizontal: spacing.xl },
  userMessage: { backgroundColor: palette.gold, borderRadius: radii.md, paddingHorizontal: spacing.lg, paddingVertical: spacing.md },
  userMessageRow: { justifyContent: 'flex-end' },
  userMessageText: { color: palette.ink, fontWeight: '600' },
});
