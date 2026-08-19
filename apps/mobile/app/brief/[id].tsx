import { router, useLocalSearchParams } from 'expo-router';

import { DailyBriefDetailScreen } from '@/src/features/briefs/DailyBriefDetailScreen';

export default function DailyBriefDetailRoute() {
  const { id } = useLocalSearchParams<{ id: string }>();

  return (
    <DailyBriefDetailScreen
      onAskAI={(context) =>
        router.push({
          pathname: '/chat',
          params: {
            context: context.chatContext,
            briefDate: context.reportDate,
            briefId: context.reportId,
            briefTitle: context.reportTitle,
          },
        })
      }
      onBack={() => router.back()}
      reportId={id}
    />
  );
}
