import { Ionicons } from '@expo/vector-icons';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { AppScreen } from '@/src/components/AppScreen';
import { palette, radii, spacing, typography } from '@/src/theme/tokens';

type PrivacyPolicyScreenProps = {
  onBack?: () => void;
};

const sections = [
  {
    title: '账号与身份',
    paragraphs: ['本版本不要求注册或登录。', '应用不收集姓名、手机号、邮箱、证件号或公司账号。'],
  },
  {
    title: '输入与研究问答',
    paragraphs: ['本版本不向合润服务器上传用户输入。', '研究助手基于应用内置的非敏感样本在本地返回预置结果。'],
  },
  {
    title: '设备数据',
    paragraphs: ['应用不使用定位、通讯录、相机、麦克风、广告标识符或跨应用跟踪。', '应用仅使用 iOS 提供的本地存储与基础系统能力以保证正常运行。'],
  },
  {
    title: '后续版本',
    paragraphs: ['若后续版本接入账号、内部服务或诊断系统，合润将在功能发布前更新隐私政策和 App Store 数据披露。'],
  },
] as const;

export function PrivacyPolicyScreen({ onBack }: PrivacyPolicyScreenProps) {
  return (
    <AppScreen>
      <View style={styles.header}>
        <Pressable accessibilityLabel="返回" accessibilityRole="button" onPress={onBack} style={styles.backButton}>
          <Ionicons color={palette.paper} name="chevron-back" size={20} />
        </Pressable>
        <Text style={styles.headerTitle}>隐私政策</Text>
        <View style={styles.headerSpacer} />
      </View>

      <View style={styles.hero}>
        <Text style={styles.eyebrow}>PRIVACY</Text>
        <Text style={styles.title}>合润移动端隐私说明</Text>
        <Text style={styles.updatedAt}>更新日期：2026年8月19日</Text>
      </View>

      {sections.map((section) => (
        <View key={section.title} style={styles.section}>
          <Text style={styles.sectionTitle}>{section.title}</Text>
          {section.paragraphs.map((paragraph) => (
            <Text key={paragraph} style={styles.paragraph}>{paragraph}</Text>
          ))}
        </View>
      ))}

      <View style={styles.notice}>
        <Text style={styles.noticeText}>如对本政策有疑问，请通过公司内部流程联系合润信息技术管理人员。</Text>
      </View>
    </AppScreen>
  );
}

const styles = StyleSheet.create({
  backButton: { alignItems: 'center', borderColor: palette.line, borderRadius: radii.pill, borderWidth: 1, height: 38, justifyContent: 'center', width: 38 },
  eyebrow: { color: palette.gold, fontSize: typography.micro, fontWeight: '700', letterSpacing: 1.4 },
  header: { alignItems: 'center', flexDirection: 'row', justifyContent: 'space-between', paddingTop: spacing.sm },
  headerSpacer: { width: 38 },
  headerTitle: { color: palette.paper, fontSize: 16, fontWeight: '700' },
  hero: { marginTop: spacing.xxxl },
  notice: { backgroundColor: palette.inkSoft, borderRadius: radii.md, marginTop: spacing.xxl, padding: spacing.lg },
  noticeText: { color: palette.mist, fontSize: 11, lineHeight: 18 },
  paragraph: { color: palette.mist, fontSize: 13, lineHeight: 22, marginTop: spacing.sm },
  section: { borderTopColor: palette.line, borderTopWidth: 1, marginTop: spacing.xxl, paddingTop: spacing.xl },
  sectionTitle: { color: palette.paper, fontSize: typography.heading, fontWeight: '700' },
  title: { color: palette.paper, fontSize: typography.title, fontWeight: '700', lineHeight: 32, marginTop: spacing.md },
  updatedAt: { color: palette.muted, fontSize: typography.meta, marginTop: spacing.md },
});
