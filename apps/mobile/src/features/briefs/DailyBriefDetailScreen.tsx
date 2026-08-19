import { Ionicons } from '@expo/vector-icons';
import { useEffect, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { AppScreen } from '@/src/components/AppScreen';
import { getDailyBriefById } from '@/src/services/daily-briefs';
import { palette, radii, spacing, typography } from '@/src/theme/tokens';
import type {
  BriefDecision,
  DailyBriefReport,
  HoldingScan,
  VerificationChecklistItem,
  VerificationStatus,
} from '@/src/types/daily-brief';

type AskAIContext = {
  chatContext: string;
  reportDate: string;
  reportId: string;
  reportTitle: string;
};

function buildBriefChatContext(
  report: DailyBriefReport,
  verificationStates: Record<string, VerificationStatus>,
) {
  const summaries = report.thirtySecondSummary.map((item) => item.title).join('；');
  const decisions = report.decisions.map((item) => item.title).join('；');
  const verification = report.verificationChecklist
    .map(
      (item) =>
        `${item.label}（${verificationStatusLabel[verificationStates[item.id] ?? item.status]}）`,
    )
    .join('；');
  const falsification = report.falsificationSignals.map((item) => item.title).join('；');

  return [
    `盘前早报：${report.title}（${report.date}）`,
    `30秒摘要：${summaries}`,
    `决策结论：${decisions}`,
    `验证状态：${verification}`,
    `证伪条件：${falsification}`,
  ].join('\n');
}

type DailyBriefDetailScreenProps = {
  reportId: string;
  onBack?: () => void;
  onAskAI?: (context: AskAIContext) => void;
};

const decisionSignalLabel: Record<BriefDecision['signal'], string> = {
  risk: '风险',
  watch: '观察',
  neutral: '中性',
};

const holdingRiskColor: Record<HoldingScan['risk'], string> = {
  高: palette.negative,
  中: '#A46D16',
  关注: palette.gold,
};

const verificationStatusLabel: Record<VerificationStatus, string> = {
  pending: '待验证',
  confirmed: '已确认',
  falsified: '已证伪',
};

const verificationStatusTone: Record<VerificationStatus, { background: string; color: string }> = {
  pending: { background: '#FFF4DE', color: '#A46D16' },
  confirmed: { background: '#E3F6EB', color: '#1E7F48' },
  falsified: { background: '#FBE2E2', color: '#B24343' },
};

const verificationCycle: VerificationStatus[] = ['pending', 'confirmed', 'falsified'];

function buildVerificationState(checklist: VerificationChecklistItem[]) {
  return Object.fromEntries(checklist.map((item) => [item.id, item.status])) as Record<
    string,
    VerificationStatus
  >;
}

function getNextVerificationStatus(current: VerificationStatus) {
  const currentIndex = verificationCycle.indexOf(current);
  return verificationCycle[(currentIndex + 1) % verificationCycle.length];
}

export function DailyBriefDetailScreen({
  reportId,
  onAskAI,
  onBack,
}: DailyBriefDetailScreenProps) {
  const report = getDailyBriefById(reportId);
  const [verificationStates, setVerificationStates] = useState<Record<string, VerificationStatus>>(
    {},
  );

  useEffect(() => {
    if (!report) {
      return;
    }

    setVerificationStates(buildVerificationState(report.verificationChecklist));
  }, [report]);

  if (!report) {
    return (
      <AppScreen contentContainerStyle={styles.missing}>
        <Ionicons color={palette.muted} name="document-text-outline" size={38} />
        <Text style={styles.missingTitle}>早报不存在</Text>
        <Pressable accessibilityRole="button" onPress={onBack} style={styles.outlineButton}>
          <Text style={styles.outlineButtonText}>返回今日时间线</Text>
        </Pressable>
      </AppScreen>
    );
  }

  const activeReport = report;

  function askAboutReport() {
    onAskAI?.({
      chatContext: buildBriefChatContext(activeReport, verificationStates),
      reportDate: activeReport.date,
      reportId: activeReport.id,
      reportTitle: activeReport.title,
    });
  }

  return (
    <AppScreen>
      <View style={styles.header}>
        <Pressable
          accessibilityLabel="返回"
          accessibilityRole="button"
          onPress={onBack}
          style={styles.iconButton}>
          <Ionicons color={palette.paper} name="arrow-back" size={20} />
        </Pressable>
        <Text style={styles.headerTitle}>盘前早会</Text>
        <Pressable
          accessibilityLabel="询问合润AI"
          accessibilityRole="button"
          onPress={askAboutReport}
          style={styles.iconButton}>
          <Ionicons color={palette.gold} name="sparkles-outline" size={18} />
        </Pressable>
      </View>

      <View style={styles.hero}>
        <Text style={styles.eyebrow}>MORNING BRIEF · {report.publishedAt}</Text>
        <Text style={styles.title}>{report.title}</Text>
        <View style={styles.metaRow}>
          <Text style={styles.date}>{report.date}</Text>
          <Text style={styles.metaDot}>·</Text>
          <Text style={styles.meta}>{report.readingMinutes} 分钟阅读</Text>
          <View style={styles.statusBadge}>
            <Text style={styles.statusText}>{report.statusLabel}</Text>
          </View>
        </View>
        <Text style={styles.lede}>{report.lede}</Text>
      </View>

      <View style={styles.section}>
        <View style={styles.sectionHeader}>
          <View>
            <Text style={styles.sectionEyebrow}>30 SECOND VIEW</Text>
            <Text style={styles.sectionTitle}>30秒摘要</Text>
          </View>
          <Text style={styles.sectionCount}>{report.thirtySecondSummary.length}</Text>
        </View>
        <View style={styles.summaryList}>
          {report.thirtySecondSummary.map((item) => (
            <View key={item.id} style={styles.summaryCard}>
              <Text style={styles.summaryTitle}>{item.title}</Text>
              <Text style={styles.summaryDetail}>{item.detail}</Text>
            </View>
          ))}
        </View>
      </View>

      <View style={styles.section}>
        <View style={styles.sectionHeader}>
          <View>
            <Text style={styles.sectionEyebrow}>DELTA VS YESTERDAY</Text>
            <Text style={styles.sectionTitle}>较昨日变化</Text>
          </View>
          <Text style={styles.sectionCount}>{report.changesSinceYesterday.length}</Text>
        </View>
        <View style={styles.deltaList}>
          {report.changesSinceYesterday.map((item) => (
            <View key={item.id} style={styles.deltaRow}>
              <Text style={styles.deltaTitle}>{item.title}</Text>
              <View style={styles.deltaCompareRow}>
                <Text style={styles.deltaLabel}>昨</Text>
                <Text style={styles.deltaCopy}>{item.yesterday}</Text>
              </View>
              <View style={styles.deltaCompareRow}>
                <Text style={styles.deltaLabel}>今</Text>
                <Text style={styles.deltaCopy}>{item.today}</Text>
              </View>
              <Text style={styles.deltaImplication}>对今天的含义：{item.implication}</Text>
            </View>
          ))}
        </View>
      </View>

      <View style={styles.section}>
        <View style={styles.sectionHeader}>
          <View>
            <Text style={styles.sectionEyebrow}>DECISION OVERVIEW</Text>
            <Text style={styles.sectionTitle}>盘前决策总览</Text>
          </View>
          <Text style={styles.sectionCount}>{report.decisions.length}</Text>
        </View>
        <View style={styles.decisionList}>
          {report.decisions.map((decision, index) => (
            <View key={decision.id} style={styles.decisionRow}>
              <View style={styles.decisionTopline}>
                <Text style={styles.decisionIndex}>{String(index + 1).padStart(2, '0')}</Text>
                <Text style={styles.decisionTitle}>{decision.title}</Text>
                <Text
                  style={[
                    styles.decisionSignal,
                    decision.signal === 'risk' && styles.decisionSignalRisk,
                  ]}>
                  {decisionSignalLabel[decision.signal]}
                </Text>
              </View>
              <Text style={styles.decisionSummary}>{decision.summary}</Text>
            </View>
          ))}
        </View>
      </View>

      <View style={styles.section}>
        <View style={styles.sectionHeader}>
          <View>
            <Text style={styles.sectionEyebrow}>VERIFY TODAY</Text>
            <Text style={styles.sectionTitle}>今日如何验证</Text>
          </View>
          <Text style={styles.sectionCount}>{report.verificationChecklist.length}</Text>
        </View>
        <View style={styles.verificationList}>
          {report.verificationChecklist.map((item, index) => {
            const status = verificationStates[item.id] ?? item.status;
            const tone = verificationStatusTone[status];

            return (
              <Pressable
                accessibilityLabel={`验证项 ${item.label} 当前状态 ${verificationStatusLabel[status]}`}
                accessibilityRole="button"
                key={item.id}
                onPress={() =>
                  setVerificationStates((current) => ({
                    ...current,
                    [item.id]: getNextVerificationStatus(current[item.id] ?? item.status),
                  }))
                }
                style={({ pressed }) => [
                  styles.verificationCard,
                  pressed && styles.pressed,
                ]}>
                <View style={styles.verificationTopline}>
                  <Text style={styles.verificationIndex}>{String(index + 1).padStart(2, '0')}</Text>
                  <Text style={styles.verificationTitle}>{item.label}</Text>
                  <View style={[styles.verificationBadge, { backgroundColor: tone.background }]}>
                    <Text style={[styles.verificationBadgeText, { color: tone.color }]}>
                      {verificationStatusLabel[status]}
                    </Text>
                  </View>
                </View>
                <Text style={styles.verificationDetail}>{item.detail}</Text>
              </Pressable>
            );
          })}
        </View>
      </View>

      <View style={styles.section}>
        <View style={styles.sectionHeader}>
          <View>
            <Text style={styles.sectionEyebrow}>FALSIFICATION</Text>
            <Text style={styles.sectionTitle}>今天如何证伪</Text>
          </View>
          <Text style={styles.sectionCount}>{report.falsificationSignals.length}</Text>
        </View>
        <View style={styles.falsificationList}>
          {report.falsificationSignals.map((item) => (
            <View key={item.id} style={styles.falsificationCard}>
              <Text style={styles.falsificationTitle}>{item.title}</Text>
              <Text style={styles.falsificationLabel}>什么情况算证伪</Text>
              <Text style={styles.falsificationCopy}>{item.trigger}</Text>
              <Text style={styles.falsificationAction}>如果出现：{item.action}</Text>
            </View>
          ))}
        </View>
      </View>

      <View style={styles.section}>
        <View style={styles.sectionHeader}>
          <View>
            <Text style={styles.sectionEyebrow}>PORTFOLIO IMPACT</Text>
            <Text style={styles.sectionTitle}>持仓影响</Text>
          </View>
          <Text style={styles.sectionCount}>{report.holdings.length}</Text>
        </View>
        <View style={styles.holdingsList}>
          {report.holdings.map((holding) => (
            <View key={holding.code} style={styles.holdingRow}>
              <View style={styles.holdingTopline}>
                <View>
                  <Text style={styles.holdingName}>{holding.name}</Text>
                  <Text style={styles.holdingCode}>
                    {holding.code} · {holding.assetType}
                  </Text>
                </View>
                <View style={styles.holdingChangeBlock}>
                  <Text
                    style={[
                      styles.holdingChange,
                      holding.dailyChange.startsWith('+') ? styles.metricUp : styles.metricDown,
                    ]}>
                    {holding.dailyChange}
                  </Text>
                  <Text style={[styles.holdingRisk, { color: holdingRiskColor[holding.risk] }]}>
                    {holding.risk}风险
                  </Text>
                </View>
              </View>
              <View style={styles.periodRow}>
                <Text style={styles.periodText}>5日 {holding.fiveDayChange}</Text>
                <Text style={styles.periodText}>20日 {holding.twentyDayChange}</Text>
              </View>
              <Text style={styles.holdingConclusion}>{holding.conclusion}</Text>
            </View>
          ))}
        </View>
      </View>

      <View style={styles.section}>
        <View style={styles.sectionHeader}>
          <View>
            <Text style={styles.sectionEyebrow}>SCENARIOS</Text>
            <Text style={styles.sectionTitle}>今日市场情景</Text>
          </View>
          <Text style={styles.sectionCount}>{report.scenarios.length}</Text>
        </View>
        <View style={styles.scenarioList}>
          {report.scenarios.map((scenario) => (
            <View key={scenario.name} style={styles.scenarioRow}>
              <View style={styles.scenarioTopline}>
                <Text style={styles.scenarioTitle}>{scenario.name}</Text>
                <View style={styles.probabilityBadge}>
                  <Text style={styles.probabilityText}>{scenario.probability}</Text>
                </View>
              </View>
              <Text style={styles.scenarioLabel}>触发条件</Text>
              <Text style={styles.scenarioCopy}>{scenario.trigger}</Text>
              <Text style={styles.scenarioFocus}>应对：{scenario.focus}</Text>
            </View>
          ))}
        </View>
      </View>

      <View style={styles.section}>
        <View style={styles.sectionHeader}>
          <View>
            <Text style={styles.sectionEyebrow}>EVIDENCE</Text>
            <Text style={styles.sectionTitle}>数据边界与证据链</Text>
          </View>
        </View>
        <View style={styles.evidenceList}>
          {report.evidence.map((item) => (
            <View key={item.label} style={styles.evidenceRow}>
              <View
                style={[
                  styles.evidenceDot,
                  item.state === 'degraded' && styles.evidenceDotDegraded,
                ]}
              />
              <View style={styles.evidenceCopy}>
                <Text style={styles.evidenceLabel}>{item.label}</Text>
                <Text style={styles.evidenceDetail}>{item.detail}</Text>
              </View>
            </View>
          ))}
        </View>
      </View>

      <View style={styles.section}>
        <View style={styles.sectionHeader}>
          <View>
            <Text style={styles.sectionEyebrow}>MARKET SNAPSHOT</Text>
            <Text style={styles.sectionTitle}>市场快照</Text>
          </View>
        </View>
        <View style={styles.marketState}>
          <Text style={styles.sectionEyebrow}>今日市场状态</Text>
          <Text style={styles.marketStateText}>{report.marketState}</Text>
          <Text style={styles.cutoff}>事实截止 {report.cutoffAt}</Text>
        </View>
        <ScrollView
          contentContainerStyle={styles.marketMetrics}
          horizontal
          showsHorizontalScrollIndicator={false}>
          {report.marketMetrics.map((metric) => (
            <View key={metric.label} style={styles.metricItem}>
              <Text style={styles.metricLabel}>{metric.label}</Text>
              <Text style={styles.metricValue}>{metric.value}</Text>
              <Text
                style={[
                  styles.metricChange,
                  metric.direction === 'up' && styles.metricUp,
                  metric.direction === 'down' && styles.metricDown,
                ]}>
                {metric.change}
              </Text>
              <Text style={styles.metricContext}>{metric.context}</Text>
            </View>
          ))}
        </ScrollView>
      </View>

      <Pressable
        accessibilityLabel="基于本报告追问"
        accessibilityRole="button"
        onPress={askAboutReport}
        style={({ pressed }) => [styles.askButton, pressed && styles.pressed]}>
        <Ionicons color={palette.white} name="sparkles-outline" size={18} />
        <Text style={styles.askButtonText}>基于本报告追问</Text>
      </Pressable>
      <Text style={styles.disclaimer}>
        当前页面使用内置非敏感样本离线演示，仅供早会流程评估，不构成投资建议或交易指令。
      </Text>
    </AppScreen>
  );
}

const styles = StyleSheet.create({
  askButton: {
    alignItems: 'center',
    backgroundColor: palette.gold,
    borderRadius: radii.md,
    flexDirection: 'row',
    gap: spacing.sm,
    justifyContent: 'center',
    marginTop: spacing.xxxl,
    padding: spacing.lg,
  },
  askButtonText: { color: palette.white, fontSize: 14, fontWeight: '700' },
  cutoff: { color: palette.muted, fontSize: typography.micro, marginTop: spacing.md },
  date: { color: palette.goldSoft, fontSize: 12, fontWeight: '700' },
  decisionIndex: {
    color: palette.gold,
    fontSize: typography.micro,
    fontVariant: ['tabular-nums'],
    fontWeight: '800',
    width: 25,
  },
  decisionList: { marginTop: spacing.lg },
  decisionRow: { borderTopColor: palette.line, borderTopWidth: 1, paddingVertical: spacing.lg },
  decisionSignal: { color: palette.gold, fontSize: typography.micro, fontWeight: '700' },
  decisionSignalRisk: { color: palette.negative },
  decisionSummary: {
    color: palette.mist,
    fontSize: 13,
    lineHeight: 21,
    marginLeft: 25,
    marginTop: spacing.sm,
  },
  decisionTitle: { color: palette.paper, flex: 1, fontSize: 15, fontWeight: '700' },
  decisionTopline: { alignItems: 'center', flexDirection: 'row', gap: spacing.sm },
  deltaCompareRow: { flexDirection: 'row', gap: spacing.md, marginTop: spacing.sm },
  deltaCopy: { color: palette.mist, flex: 1, fontSize: 13, lineHeight: 20 },
  deltaImplication: {
    color: palette.paper,
    fontSize: 12,
    fontWeight: '600',
    lineHeight: 19,
    marginTop: spacing.md,
  },
  deltaLabel: {
    color: palette.gold,
    fontSize: typography.micro,
    fontWeight: '800',
    marginTop: 2,
    width: 16,
  },
  deltaList: { marginTop: spacing.lg },
  deltaRow: {
    backgroundColor: palette.inkElevated,
    borderColor: palette.line,
    borderRadius: radii.md,
    borderWidth: 1,
    marginBottom: spacing.md,
    padding: spacing.lg,
  },
  deltaTitle: { color: palette.paper, fontSize: 15, fontWeight: '700' },
  disclaimer: {
    color: palette.muted,
    fontSize: typography.micro,
    lineHeight: 16,
    marginBottom: spacing.lg,
    marginTop: spacing.md,
    textAlign: 'center',
  },
  evidenceCopy: { flex: 1 },
  evidenceDetail: { color: palette.muted, fontSize: 12, lineHeight: 19, marginTop: 4 },
  evidenceDot: {
    backgroundColor: palette.positive,
    borderRadius: radii.pill,
    height: 7,
    marginTop: 5,
    width: 7,
  },
  evidenceDotDegraded: { backgroundColor: '#C68A22' },
  evidenceLabel: { color: palette.paper, fontSize: 13, fontWeight: '700' },
  evidenceList: { marginTop: spacing.lg },
  evidenceRow: {
    borderTopColor: palette.line,
    borderTopWidth: 1,
    flexDirection: 'row',
    gap: spacing.md,
    paddingVertical: spacing.md,
  },
  eyebrow: { color: palette.gold, fontSize: typography.micro, fontWeight: '800', letterSpacing: 1.4 },
  falsificationAction: {
    color: palette.paper,
    fontSize: 12,
    fontWeight: '600',
    lineHeight: 19,
    marginTop: spacing.md,
  },
  falsificationCard: {
    backgroundColor: palette.inkElevated,
    borderColor: palette.line,
    borderRadius: radii.md,
    borderWidth: 1,
    marginBottom: spacing.md,
    padding: spacing.lg,
  },
  falsificationCopy: { color: palette.mist, fontSize: 13, lineHeight: 20, marginTop: 4 },
  falsificationLabel: { color: palette.muted, fontSize: typography.micro, fontWeight: '700', marginTop: spacing.md },
  falsificationList: { marginTop: spacing.lg },
  falsificationTitle: { color: palette.paper, fontSize: 15, fontWeight: '700' },
  header: {
    alignItems: 'center',
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingTop: spacing.sm,
  },
  headerTitle: { color: palette.paper, fontSize: 14, fontWeight: '700' },
  hero: { marginTop: spacing.xxxl },
  holdingChange: { fontSize: 16, fontVariant: ['tabular-nums'], fontWeight: '800' },
  holdingChangeBlock: { alignItems: 'flex-end' },
  holdingCode: { color: palette.muted, fontSize: typography.micro, marginTop: 3 },
  holdingConclusion: { color: palette.mist, fontSize: 12, lineHeight: 19, marginTop: spacing.md },
  holdingName: { color: palette.paper, fontSize: 15, fontWeight: '700' },
  holdingRisk: { fontSize: 9, fontWeight: '700', marginTop: 3 },
  holdingRow: { borderTopColor: palette.line, borderTopWidth: 1, paddingVertical: spacing.lg },
  holdingsList: { marginTop: spacing.lg },
  holdingTopline: {
    alignItems: 'flex-start',
    flexDirection: 'row',
    justifyContent: 'space-between',
  },
  iconButton: {
    alignItems: 'center',
    borderColor: palette.line,
    borderRadius: radii.pill,
    borderWidth: 1,
    height: 36,
    justifyContent: 'center',
    width: 36,
  },
  lede: { color: palette.mist, fontSize: 14, lineHeight: 22, marginTop: spacing.lg },
  marketMetrics: { gap: spacing.md, paddingTop: spacing.lg },
  marketState: {
    backgroundColor: palette.inkSoft,
    borderLeftColor: palette.gold,
    borderLeftWidth: 3,
    borderRadius: radii.md,
    marginTop: spacing.lg,
    padding: spacing.lg,
  },
  marketStateText: {
    color: palette.paper,
    fontSize: 17,
    fontWeight: '700',
    lineHeight: 26,
    marginTop: spacing.sm,
  },
  meta: { color: palette.muted, fontSize: 11 },
  metaDot: { color: palette.muted },
  metaRow: {
    alignItems: 'center',
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 6,
    marginTop: spacing.lg,
  },
  metricChange: { fontSize: 13, fontVariant: ['tabular-nums'], fontWeight: '700', marginTop: spacing.sm },
  metricContext: { color: palette.muted, fontSize: 10, lineHeight: 15, marginTop: spacing.sm },
  metricDown: { color: palette.negative },
  metricItem: {
    backgroundColor: palette.inkElevated,
    borderColor: palette.line,
    borderRadius: radii.md,
    borderWidth: 1,
    padding: spacing.lg,
    width: 146,
  },
  metricLabel: { color: palette.muted, fontSize: 11 },
  metricUp: { color: palette.positive },
  metricValue: {
    color: palette.paper,
    fontSize: 17,
    fontVariant: ['tabular-nums'],
    fontWeight: '700',
    marginTop: spacing.sm,
  },
  missing: { alignItems: 'center', justifyContent: 'center' },
  missingTitle: { color: palette.paper, fontSize: typography.heading, fontWeight: '700', marginTop: spacing.lg },
  outlineButton: {
    borderColor: palette.gold,
    borderRadius: radii.pill,
    borderWidth: 1,
    marginTop: spacing.xl,
    paddingHorizontal: spacing.lg,
    paddingVertical: spacing.md,
  },
  outlineButtonText: { color: palette.gold, fontSize: 13, fontWeight: '700' },
  periodRow: { flexDirection: 'row', gap: spacing.lg, marginTop: spacing.md },
  periodText: { color: palette.muted, fontSize: 11, fontVariant: ['tabular-nums'] },
  pressed: { opacity: 0.64 },
  probabilityBadge: {
    backgroundColor: palette.inkSoft,
    borderRadius: radii.pill,
    paddingHorizontal: spacing.md,
    paddingVertical: 5,
  },
  probabilityText: { color: palette.gold, fontSize: typography.micro, fontWeight: '800' },
  scenarioCopy: { color: palette.mist, fontSize: 12, lineHeight: 19, marginTop: 4 },
  scenarioFocus: {
    color: palette.paper,
    fontSize: 12,
    fontWeight: '600',
    lineHeight: 19,
    marginTop: spacing.md,
  },
  scenarioLabel: { color: palette.muted, fontSize: typography.micro, fontWeight: '700', marginTop: spacing.md },
  scenarioList: { marginTop: spacing.lg },
  scenarioRow: { borderTopColor: palette.line, borderTopWidth: 1, paddingVertical: spacing.lg },
  scenarioTitle: { color: palette.paper, flex: 1, fontSize: 14, fontWeight: '700', lineHeight: 20 },
  scenarioTopline: { alignItems: 'flex-start', flexDirection: 'row', gap: spacing.md },
  section: { marginTop: spacing.xxxl },
  sectionCount: { color: palette.gold, fontSize: 22, fontVariant: ['tabular-nums'], fontWeight: '700' },
  sectionEyebrow: { color: palette.gold, fontSize: typography.micro, fontWeight: '800', letterSpacing: 1.2 },
  sectionHeader: { alignItems: 'flex-end', flexDirection: 'row', justifyContent: 'space-between' },
  sectionTitle: { color: palette.paper, fontSize: typography.heading, fontWeight: '700', marginTop: spacing.sm },
  statusBadge: {
    backgroundColor: '#FFF0D8',
    borderRadius: radii.pill,
    marginLeft: spacing.sm,
    paddingHorizontal: spacing.sm,
    paddingVertical: 4,
  },
  statusText: { color: '#9B6010', fontSize: 9, fontWeight: '800' },
  summaryCard: {
    backgroundColor: palette.inkElevated,
    borderColor: palette.line,
    borderRadius: radii.md,
    borderWidth: 1,
    marginBottom: spacing.md,
    padding: spacing.lg,
  },
  summaryDetail: { color: palette.mist, fontSize: 13, lineHeight: 21, marginTop: spacing.sm },
  summaryList: { marginTop: spacing.lg },
  summaryTitle: { color: palette.paper, fontSize: 15, fontWeight: '700' },
  title: {
    color: palette.paper,
    fontSize: 29,
    fontWeight: '800',
    letterSpacing: -0.5,
    lineHeight: 38,
    marginTop: spacing.sm,
  },
  verificationBadge: {
    borderRadius: radii.pill,
    paddingHorizontal: spacing.sm,
    paddingVertical: 5,
  },
  verificationBadgeText: { fontSize: 10, fontWeight: '800' },
  verificationCard: {
    backgroundColor: palette.inkElevated,
    borderColor: palette.line,
    borderRadius: radii.md,
    borderWidth: 1,
    marginBottom: spacing.md,
    padding: spacing.lg,
  },
  verificationDetail: { color: palette.mist, fontSize: 13, lineHeight: 20, marginTop: spacing.md },
  verificationIndex: {
    color: palette.gold,
    fontSize: typography.micro,
    fontVariant: ['tabular-nums'],
    fontWeight: '800',
    width: 25,
  },
  verificationList: { marginTop: spacing.lg },
  verificationTitle: { color: palette.paper, flex: 1, fontSize: 14, fontWeight: '700', lineHeight: 20 },
  verificationTopline: { alignItems: 'center', flexDirection: 'row', gap: spacing.sm },
});
