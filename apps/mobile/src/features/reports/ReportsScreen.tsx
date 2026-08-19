import { Ionicons } from '@expo/vector-icons';
import { useMemo, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';

import { AppScreen } from '@/src/components/AppScreen';
import { BrandMark } from '@/src/components/BrandMark';
import { researchReports } from '@/src/data/mock-data';
import { filterReports } from '@/src/services/reports';
import { palette, radii, spacing, typography } from '@/src/theme/tokens';
import type { ReportFilterCategory } from '@/src/types/research';

type ReportsScreenProps = {
  onOpenReport?: (reportId: string) => void;
};

const categories: ReportFilterCategory[] = ['全部', '策略观点', '行业深度', '公司跟踪', '宏观研究'];

export function formatReportDate(publishedAt: string): string {
  return new Intl.DateTimeFormat('zh-CN', {
    day: 'numeric',
    month: 'short',
    timeZone: 'Asia/Shanghai',
  }).format(new Date(publishedAt));
}

export function ReportsScreen({ onOpenReport }: ReportsScreenProps) {
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState<ReportFilterCategory>('全部');
  const visibleReports = useMemo(
    () => filterReports(researchReports, { category, query }),
    [category, query],
  );

  return (
    <AppScreen>
      <View style={styles.header}>
        <BrandMark />
        <Text style={styles.permission}>离线样本</Text>
      </View>

      <View style={styles.titleBlock}>
        <Text style={styles.eyebrow}>RESEARCH LIBRARY</Text>
        <Text style={styles.title}>研报中心</Text>
        <Text style={styles.subtitle}>浏览策略、行业与公司研究样本，内容保存在应用内。</Text>
      </View>

      <View style={styles.searchBox}>
        <Ionicons color={palette.muted} name="search" size={18} />
        <TextInput
          accessibilityLabel="搜索研报"
          autoCapitalize="none"
          onChangeText={setQuery}
          placeholder="搜索标题、作者、行业或标签"
          placeholderTextColor={palette.muted}
          returnKeyType="search"
          style={styles.searchInput}
          value={query}
        />
        {query ? (
          <Pressable accessibilityLabel="清空搜索" onPress={() => setQuery('')}>
            <Ionicons color={palette.muted} name="close-circle" size={18} />
          </Pressable>
        ) : null}
      </View>

      <ScrollView
        contentContainerStyle={styles.filters}
        horizontal
        showsHorizontalScrollIndicator={false}>
        {categories.map((item) => {
          const selected = item === category;
          return (
            <Pressable
              accessibilityLabel={`筛选${item}`}
              accessibilityRole="button"
              key={item}
              onPress={() => setCategory(item)}
              style={styles.filterButton}>
              <Text style={[styles.filterText, selected && styles.filterTextActive]}>{item}</Text>
              <View style={[styles.filterRule, selected && styles.filterRuleActive]} />
            </Pressable>
          );
        })}
      </ScrollView>

      <View style={styles.resultHeader}>
        <Text style={styles.resultTitle}>{category === '全部' ? '全部研究' : category}</Text>
        <Text style={styles.resultCount}>共 {visibleReports.length} 篇</Text>
      </View>

      {visibleReports.length ? (
        <View style={styles.reportList}>
          {visibleReports.map((report, index) => (
            <Pressable
              accessibilityRole="button"
              key={report.id}
              onPress={() => onOpenReport?.(report.id)}
              style={({ pressed }) => [
                styles.reportRow,
                index === 0 && styles.reportRowFirst,
                pressed && styles.pressed,
              ]}>
              <View style={styles.reportTopline}>
                <View style={styles.categoryLabel}>
                  <Text style={styles.categoryText}>{report.category}</Text>
                </View>
                <Text style={styles.reportDate}>{formatReportDate(report.publishedAt)}</Text>
              </View>
              <Text style={styles.reportTitle}>{report.title}</Text>
              <Text numberOfLines={2} style={styles.reportSummary}>
                {report.summary}
              </Text>
              <View style={styles.reportFooter}>
                <View style={styles.authorLine}>
                  <View style={styles.authorAvatar}>
                    <Text style={styles.authorAvatarText}>{report.author.slice(0, 1)}</Text>
                  </View>
                  <Text style={styles.author}>{report.author}</Text>
                  <Text style={styles.separator}>·</Text>
                  <Text style={styles.readTime}>{report.readMinutes} 分钟</Text>
                </View>
                <View style={styles.accessLine}>
                  <Ionicons color={palette.muted} name="lock-closed" size={11} />
                  <Text style={styles.accessText}>{report.accessLevel}</Text>
                </View>
              </View>
            </Pressable>
          ))}
        </View>
      ) : (
        <View style={styles.emptyState}>
          <Ionicons color={palette.muted} name="document-text-outline" size={28} />
          <Text style={styles.emptyTitle}>没有匹配的研报</Text>
          <Text style={styles.emptyCopy}>调整关键词或切换分类后重试。</Text>
        </View>
      )}
    </AppScreen>
  );
}

const styles = StyleSheet.create({
  accessLine: { alignItems: 'center', flexDirection: 'row', gap: 4 },
  accessText: { color: palette.muted, fontSize: typography.micro },
  author: { color: palette.mist, fontSize: 11 },
  authorAvatar: { alignItems: 'center', backgroundColor: palette.inkSoft, borderRadius: radii.pill, height: 22, justifyContent: 'center', width: 22 },
  authorAvatarText: { color: palette.goldSoft, fontSize: 9, fontWeight: '700' },
  authorLine: { alignItems: 'center', flexDirection: 'row', gap: 6 },
  categoryLabel: { borderColor: palette.line, borderRadius: radii.pill, borderWidth: 1, paddingHorizontal: spacing.sm, paddingVertical: 5 },
  categoryText: { color: palette.gold, fontSize: typography.micro, fontWeight: '600' },
  emptyCopy: { color: palette.muted, fontSize: 12, marginTop: spacing.sm },
  emptyState: { alignItems: 'center', borderTopColor: palette.line, borderTopWidth: 1, paddingVertical: spacing.xxxl },
  emptyTitle: { color: palette.paper, fontSize: typography.body, fontWeight: '600', marginTop: spacing.lg },
  eyebrow: { color: palette.gold, fontSize: typography.micro, fontWeight: '700', letterSpacing: 1.5 },
  filterButton: { paddingTop: spacing.lg },
  filterRule: { backgroundColor: 'transparent', height: 2, marginTop: spacing.md },
  filterRuleActive: { backgroundColor: palette.gold },
  filters: { gap: spacing.xl },
  filterText: { color: palette.muted, fontSize: 13 },
  filterTextActive: { color: palette.paper, fontWeight: '600' },
  header: { alignItems: 'center', flexDirection: 'row', justifyContent: 'space-between', paddingTop: spacing.sm },
  permission: { color: palette.muted, fontSize: typography.micro },
  pressed: { opacity: 0.62 },
  readTime: { color: palette.muted, fontSize: 11 },
  reportDate: { color: palette.muted, fontSize: typography.meta },
  reportFooter: { alignItems: 'center', flexDirection: 'row', justifyContent: 'space-between', marginTop: spacing.lg },
  reportList: { marginTop: spacing.sm },
  reportRow: { borderTopColor: palette.line, borderTopWidth: 1, paddingVertical: spacing.xl },
  reportRowFirst: { borderTopWidth: 0 },
  reportSummary: { color: palette.mist, fontSize: 13, lineHeight: 20, marginTop: spacing.sm },
  reportTitle: { color: palette.paper, fontSize: 17, fontWeight: '600', lineHeight: 25, marginTop: spacing.md },
  reportTopline: { alignItems: 'center', flexDirection: 'row', justifyContent: 'space-between' },
  resultCount: { color: palette.muted, fontSize: typography.meta },
  resultHeader: { alignItems: 'center', borderBottomColor: palette.line, borderBottomWidth: 1, flexDirection: 'row', justifyContent: 'space-between', marginTop: spacing.xl, paddingBottom: spacing.md },
  resultTitle: { color: palette.paper, fontSize: typography.heading, fontWeight: '700' },
  searchBox: { alignItems: 'center', backgroundColor: palette.inkElevated, borderColor: palette.line, borderRadius: radii.md, borderWidth: 1, flexDirection: 'row', gap: spacing.sm, marginTop: spacing.xxl, paddingHorizontal: spacing.lg },
  searchInput: { color: palette.paper, flex: 1, fontSize: 13, height: 48 },
  separator: { color: palette.muted, fontSize: 10 },
  subtitle: { color: palette.mist, fontSize: 13, lineHeight: 21, marginTop: spacing.sm },
  title: { color: palette.paper, fontSize: typography.title, fontWeight: '700', marginTop: spacing.sm },
  titleBlock: { marginTop: spacing.xxxl },
});
