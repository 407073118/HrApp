import { Ionicons } from '@expo/vector-icons';
import { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { AppScreen } from '@/src/components/AppScreen';
import { BrandMark } from '@/src/components/BrandMark';
import { SectionHeader } from '@/src/components/SectionHeader';
import { buildMainFocusChatContext, decisionDashboard } from '@/src/data/decision-dashboard';
import { palette, radii, spacing, typography } from '@/src/theme/tokens';
import type { DecisionImpact, DecisionVerificationTask } from '@/src/types/decision-dashboard';

type HomeScreenProps = {
  now?: Date;
  onOpenBrief?: (reportId: string) => void;
  onOpenReport?: (reportId: string) => void;
  onAskMainFocus?: (context: string) => void;
};

export function formatResearchDate(now: Date): string {
  const date = new Intl.DateTimeFormat('zh-CN', {
    day: 'numeric',
    month: 'long',
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
  }).format(now);
  const weekday = new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    weekday: 'long',
  }).format(now);

  return `${date} · ${weekday}`;
}

function getImpactToneStyle(tone: DecisionImpact['tone']) {
  if (tone === 'risk') {
    return styles.impactToneRisk;
  }

  if (tone === 'confirm') {
    return styles.impactToneConfirm;
  }

  return styles.impactToneWatch;
}

function getTaskAccessibilityLabel(task: DecisionVerificationTask) {
  if (task.state === 'confirmed') {
    return `将 ${task.title} 标记为待验证`;
  }

  return `将 ${task.title} 标记为已确认`;
}

export function HomeScreen({
  now = new Date(),
  onAskMainFocus,
  onOpenBrief,
  onOpenReport,
}: HomeScreenProps) {
  const [verificationTasks, setVerificationTasks] = useState(decisionDashboard.verificationTasks);

  const confirmedCount = verificationTasks.filter((task) => task.state === 'confirmed').length;

  function toggleVerificationTask(taskId: string) {
    setVerificationTasks((current) =>
      current.map((task) =>
        task.id === taskId
          ? {
              ...task,
              state: task.state === 'confirmed' ? 'pending' : 'confirmed',
            }
          : task,
      ),
    );
  }

  return (
    <AppScreen>
      <View style={styles.topbar}>
        <BrandMark />
        <View accessibilityLabel="iPhone 内部版" style={styles.avatar}>
          <Text style={styles.avatarText}>内</Text>
          <View style={styles.onlineDot} />
        </View>
      </View>

      <View style={styles.intro}>
        <Text style={styles.date}>{formatResearchDate(now)}</Text>
        <Text style={styles.workspaceTitle}>今日决策台</Text>
        <Text style={styles.workspaceSummary}>盘前先判断，盘中只验证。</Text>
      </View>

      <View style={styles.focusSection}>
        <View style={styles.focusHeader}>
          <View style={styles.focusHeading}>
            <Text style={styles.focusEyebrow}>TODAY&apos;S CALL</Text>
            <Text style={styles.focusTitleLabel}>今日主矛盾</Text>
          </View>
          <Text style={styles.focusUpdatedAt}>更新于 {decisionDashboard.focus.updatedAt}</Text>
        </View>

        <Text style={styles.focusTitle}>{decisionDashboard.focus.title}</Text>
        <View style={styles.focusMetaRow}>
          <View style={styles.focusPriorityChip}>
            <Text style={styles.focusPriorityText}>{decisionDashboard.focus.priority}</Text>
          </View>
          <Text style={styles.focusMetaText}>{decisionDashboard.focus.verificationWindow}</Text>
          <Text style={styles.focusMetaDivider}>·</Text>
          <Text style={styles.focusStateText}>{decisionDashboard.focus.state}</Text>
        </View>
        <Text style={styles.focusSummary}>{decisionDashboard.focus.summary}</Text>

        <Pressable
          accessibilityLabel="追问主矛盾"
          accessibilityRole="button"
          onPress={() => onAskMainFocus?.(buildMainFocusChatContext(verificationTasks))}
          style={({ pressed }) => [styles.askButton, pressed && styles.pressed]}>
          <Ionicons color={palette.gold} name="sparkles-outline" size={15} />
          <Text style={styles.askButtonText}>追问主矛盾</Text>
        </Pressable>
      </View>

      <View style={styles.section}>
        <SectionHeader eyebrow="PORTFOLIO" title="组合影响" trailing="先处理组合，再外推行业" />
        <View style={styles.compactList}>
          {decisionDashboard.portfolioImpacts.map((impact, index) => (
            <View
              key={impact.id}
              style={[styles.compactRow, index === 0 && styles.compactRowFirst]}>
              <View style={[styles.impactTone, getImpactToneStyle(impact.tone)]} />
              <View style={styles.compactCopy}>
                <Text style={styles.impactMeta}>
                  {impact.importance} · {impact.timing}
                </Text>
                <Text style={styles.compactTitle}>{impact.title}</Text>
                <Text style={styles.compactDetail}>{impact.detail}</Text>
              </View>
            </View>
          ))}
        </View>
      </View>

      <View style={styles.section}>
        <SectionHeader
          eyebrow="VERIFY"
          title="今日验证"
          trailing={`${confirmedCount}/${verificationTasks.length} 已确认`}
        />
        <View style={styles.compactList}>
          {verificationTasks.map((task, index) => {
            const isConfirmed = task.state === 'confirmed';

            return (
              <Pressable
                accessibilityLabel={getTaskAccessibilityLabel(task)}
                accessibilityRole="button"
                key={task.id}
                onPress={() => toggleVerificationTask(task.id)}
                style={({ pressed }) => [
                  styles.taskRow,
                  index === 0 && styles.compactRowFirst,
                  isConfirmed && styles.taskRowConfirmed,
                  pressed && styles.pressed,
                ]}>
                <View style={styles.taskTimeBlock}>
                  <Text style={styles.taskTime}>{task.time}</Text>
                </View>
                <View style={styles.taskCopy}>
                  <Text style={styles.compactTitle}>{task.title}</Text>
                  <Text style={styles.compactDetail}>{task.detail}</Text>
                </View>
                <View style={[styles.taskStateChip, isConfirmed && styles.taskStateChipConfirmed]}>
                  <Text
                    style={[
                      styles.taskStateText,
                      isConfirmed && styles.taskStateTextConfirmed,
                    ]}>
                    {isConfirmed ? '已确认' : '待验证'}
                  </Text>
                </View>
              </Pressable>
            );
          })}
        </View>
      </View>

      <View style={styles.section}>
        <SectionHeader eyebrow="TODAY" title="今日时间线" trailing={`${decisionDashboard.timeline.length} 个节点`} />
        <View style={styles.timelineList}>
          {decisionDashboard.timeline.map((event, index) => {
            const isPublished = event.status === 'published' && event.reportId;

            return (
              <View key={event.id} style={[styles.timelineRow, index === 0 && styles.timelineRowFirst]}>
                <View style={styles.timelineMarkerColumn}>
                  <Text style={[styles.timelineTime, isPublished && styles.timelineTimeActive]}>
                    {event.time}
                  </Text>
                  <View style={[styles.timelineDot, isPublished && styles.timelineDotActive]} />
                  {index < decisionDashboard.timeline.length - 1 ? (
                    <View style={styles.timelineLine} />
                  ) : null}
                </View>

                {isPublished ? (
                  <Pressable
                    accessibilityLabel="打开A股盘前早会报告"
                    accessibilityRole="button"
                    onPress={() => onOpenBrief?.(event.reportId!)}
                    style={({ pressed }) => [styles.timelineCard, pressed && styles.pressed]}>
                    <View style={styles.timelineCardHeader}>
                      <Text style={styles.timelineStatus}>已发布</Text>
                      <Text style={styles.timelineStatusMuted}>部分数据降级</Text>
                    </View>
                    <Text style={styles.timelineCardTitle}>{event.title}</Text>
                    <Text style={styles.timelineCardSummary}>{event.summary}</Text>
                    <View style={styles.timelineCardFooter}>
                      <Text style={styles.timelineMetrics}>{event.metrics}</Text>
                      <Ionicons color={palette.gold} name="arrow-forward" size={16} />
                    </View>
                  </Pressable>
                ) : (
                  <View style={styles.timelinePlainRow}>
                    <Text style={styles.compactTitle}>{event.title}</Text>
                    <Text style={styles.timelinePending}>{event.statusLabel}</Text>
                  </View>
                )}
              </View>
            );
          })}
        </View>
      </View>

      <View style={styles.section}>
        <SectionHeader eyebrow="RELATED" title="相关研报" trailing="只保留今天需要看的" />
        <View style={styles.compactList}>
          {decisionDashboard.relatedReports.map((item, index) => (
            <Pressable
              accessibilityLabel={`打开研报 ${item.report.title}`}
              accessibilityRole="button"
              key={item.report.id}
              onPress={() => onOpenReport?.(item.report.id)}
              style={({ pressed }) => [
                styles.reportRow,
                index === 0 && styles.compactRowFirst,
                pressed && styles.pressed,
              ]}>
              <View style={styles.reportMetaBlock}>
                <Text style={styles.reportMeta}>
                  {item.report.category} · {item.report.author} · {item.report.readMinutes} 分钟
                </Text>
                <Text style={styles.compactTitle}>{item.report.title}</Text>
                <Text style={styles.compactDetail}>{item.report.summary}</Text>
                <Text style={styles.reportReason}>今天为什么看：{item.relevance}</Text>
              </View>
              <Ionicons color={palette.goldSoft} name="chevron-forward" size={18} />
            </Pressable>
          ))}
        </View>
      </View>
    </AppScreen>
  );
}

const styles = StyleSheet.create({
  askButton: {
    alignItems: 'center',
    alignSelf: 'flex-start',
    backgroundColor: palette.inkSoft,
    borderColor: palette.line,
    borderRadius: radii.pill,
    borderWidth: 1,
    flexDirection: 'row',
    gap: spacing.sm,
    marginTop: spacing.lg,
    paddingHorizontal: spacing.md,
    paddingVertical: 8,
  },
  askButtonText: {
    color: palette.gold,
    fontSize: 12,
    fontWeight: '700',
  },
  avatar: {
    alignItems: 'center',
    backgroundColor: palette.inkSoft,
    borderColor: palette.line,
    borderRadius: radii.pill,
    borderWidth: 1,
    height: 38,
    justifyContent: 'center',
    position: 'relative',
    width: 38,
  },
  avatarText: {
    color: palette.goldSoft,
    fontSize: 13,
    fontWeight: '700',
  },
  compactCopy: {
    flex: 1,
  },
  compactDetail: {
    color: palette.mist,
    fontSize: 12,
    lineHeight: 19,
    marginTop: 4,
  },
  compactList: {
    marginTop: spacing.lg,
  },
  compactRow: {
    borderTopColor: palette.line,
    borderTopWidth: 1,
    flexDirection: 'row',
    gap: spacing.md,
    paddingVertical: spacing.lg,
  },
  compactRowFirst: {
    borderTopWidth: 0,
    paddingTop: 0,
  },
  compactTitle: {
    color: palette.paper,
    fontSize: 14,
    fontWeight: '700',
    lineHeight: 20,
  },
  date: {
    color: palette.gold,
    fontSize: typography.meta,
    fontWeight: '700',
    letterSpacing: 0.5,
  },
  focusEyebrow: {
    color: palette.gold,
    fontSize: typography.micro,
    fontWeight: '700',
    letterSpacing: 1.4,
  },
  focusHeader: {
    alignItems: 'flex-start',
    flexDirection: 'row',
    justifyContent: 'space-between',
  },
  focusHeading: {
    flex: 1,
  },
  focusMetaDivider: {
    color: palette.muted,
    fontSize: typography.meta,
  },
  focusMetaRow: {
    alignItems: 'center',
    flexDirection: 'row',
    gap: spacing.sm,
    marginTop: spacing.md,
  },
  focusMetaText: {
    color: palette.goldSoft,
    fontSize: typography.meta,
    fontVariant: ['tabular-nums'],
    fontWeight: '700',
  },
  focusPriorityChip: {
    backgroundColor: palette.inkSoft,
    borderRadius: radii.pill,
    paddingHorizontal: 9,
    paddingVertical: 4,
  },
  focusPriorityText: {
    color: palette.gold,
    fontSize: typography.micro,
    fontWeight: '700',
  },
  focusSection: {
    borderBottomColor: palette.line,
    borderBottomWidth: 1,
    marginTop: spacing.xxl,
    paddingBottom: spacing.xl,
  },
  focusSummary: {
    color: palette.mist,
    fontSize: 13,
    lineHeight: 21,
    marginTop: spacing.sm,
  },
  focusStateText: {
    color: palette.negative,
    fontSize: typography.meta,
    fontWeight: '700',
  },
  focusTitle: {
    color: palette.paper,
    fontSize: 24,
    fontWeight: '700',
    letterSpacing: -0.6,
    lineHeight: 30,
    marginTop: spacing.md,
  },
  focusTitleLabel: {
    color: palette.paper,
    fontSize: typography.heading,
    fontWeight: '700',
    marginTop: spacing.sm,
  },
  focusUpdatedAt: {
    color: palette.muted,
    fontSize: typography.micro,
    marginTop: 2,
  },
  impactTone: {
    borderRadius: radii.pill,
    height: 10,
    marginTop: 5,
    width: 10,
  },
  impactToneConfirm: {
    backgroundColor: palette.positive,
  },
  impactToneRisk: {
    backgroundColor: palette.negative,
  },
  impactToneWatch: {
    backgroundColor: palette.gold,
  },
  impactMeta: {
    color: palette.goldSoft,
    fontSize: typography.micro,
    fontWeight: '700',
    letterSpacing: 0.2,
    marginBottom: 4,
  },
  intro: {
    marginTop: spacing.xxl,
  },
  onlineDot: {
    backgroundColor: palette.positive,
    borderColor: palette.ink,
    borderRadius: radii.pill,
    borderWidth: 2,
    bottom: -1,
    height: 9,
    position: 'absolute',
    right: -1,
    width: 9,
  },
  pressed: {
    opacity: 0.62,
  },
  reportMeta: {
    color: palette.muted,
    fontSize: typography.micro,
    letterSpacing: 0.3,
  },
  reportMetaBlock: {
    flex: 1,
  },
  reportReason: {
    color: palette.goldSoft,
    fontSize: 11,
    lineHeight: 17,
    marginTop: spacing.sm,
  },
  reportRow: {
    alignItems: 'flex-start',
    borderTopColor: palette.line,
    borderTopWidth: 1,
    flexDirection: 'row',
    gap: spacing.md,
    paddingVertical: spacing.lg,
  },
  section: {
    marginTop: spacing.xxxl,
  },
  taskCopy: {
    flex: 1,
  },
  taskRow: {
    alignItems: 'center',
    borderTopColor: palette.line,
    borderTopWidth: 1,
    flexDirection: 'row',
    gap: spacing.md,
    paddingVertical: spacing.lg,
  },
  taskRowConfirmed: {
    backgroundColor: '#EEF7F3',
    borderRadius: radii.md,
    marginHorizontal: -spacing.sm,
    paddingHorizontal: spacing.sm,
  },
  taskStateChip: {
    backgroundColor: palette.inkSoft,
    borderRadius: radii.pill,
    paddingHorizontal: spacing.md,
    paddingVertical: 6,
  },
  taskStateChipConfirmed: {
    backgroundColor: '#D9EEE5',
  },
  taskStateText: {
    color: palette.goldSoft,
    fontSize: typography.micro,
    fontWeight: '700',
  },
  taskStateTextConfirmed: {
    color: palette.positive,
  },
  taskTime: {
    color: palette.goldSoft,
    fontSize: 11,
    fontVariant: ['tabular-nums'],
    fontWeight: '700',
  },
  taskTimeBlock: {
    alignItems: 'center',
    backgroundColor: palette.inkSoft,
    borderRadius: radii.md,
    minWidth: 54,
    paddingHorizontal: spacing.sm,
    paddingVertical: spacing.md,
  },
  timelineCard: {
    backgroundColor: palette.inkElevated,
    borderColor: palette.line,
    borderRadius: radii.md,
    borderWidth: 1,
    flex: 1,
    padding: spacing.lg,
  },
  timelineCardFooter: {
    alignItems: 'center',
    flexDirection: 'row',
    justifyContent: 'space-between',
    marginTop: spacing.lg,
  },
  timelineCardHeader: {
    alignItems: 'center',
    flexDirection: 'row',
    justifyContent: 'space-between',
  },
  timelineCardSummary: {
    color: palette.mist,
    fontSize: 12,
    lineHeight: 19,
    marginTop: spacing.sm,
  },
  timelineCardTitle: {
    color: palette.paper,
    fontSize: 15,
    fontWeight: '700',
    lineHeight: 21,
    marginTop: spacing.md,
  },
  timelineDot: {
    backgroundColor: palette.line,
    borderRadius: radii.pill,
    height: 8,
    marginTop: spacing.sm,
    width: 8,
  },
  timelineDotActive: {
    backgroundColor: palette.gold,
  },
  timelineLine: {
    backgroundColor: palette.line,
    flex: 1,
    marginTop: 4,
    width: 1,
  },
  timelineList: {
    marginTop: spacing.lg,
  },
  timelineMarkerColumn: {
    alignItems: 'center',
    marginRight: spacing.md,
    width: 44,
  },
  timelineMetrics: {
    color: palette.muted,
    fontSize: 11,
  },
  timelinePending: {
    color: palette.muted,
    fontSize: typography.meta,
  },
  timelinePlainRow: {
    alignItems: 'center',
    borderBottomColor: palette.line,
    borderBottomWidth: 1,
    flex: 1,
    flexDirection: 'row',
    justifyContent: 'space-between',
    minHeight: 52,
    paddingBottom: spacing.lg,
  },
  timelineRow: {
    alignItems: 'stretch',
    flexDirection: 'row',
    minHeight: 70,
    paddingTop: spacing.lg,
  },
  timelineRowFirst: {
    paddingTop: 0,
  },
  timelineStatus: {
    color: palette.positive,
    fontSize: typography.micro,
    fontWeight: '700',
  },
  timelineStatusMuted: {
    color: palette.negative,
    fontSize: typography.micro,
    fontWeight: '600',
  },
  timelineTime: {
    color: palette.muted,
    fontSize: typography.micro,
    fontVariant: ['tabular-nums'],
    fontWeight: '700',
  },
  timelineTimeActive: {
    color: palette.gold,
  },
  topbar: {
    alignItems: 'center',
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingTop: spacing.sm,
  },
  workspaceSummary: {
    color: palette.mist,
    fontSize: typography.body,
    lineHeight: 22,
    marginTop: spacing.sm,
  },
  workspaceTitle: {
    color: palette.paper,
    fontSize: 28,
    fontWeight: '700',
    letterSpacing: -0.8,
    marginTop: spacing.md,
  },
});
