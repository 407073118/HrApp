import { router, useLocalSearchParams } from 'expo-router';

import { ReportDetailScreen } from '@/src/features/reports/ReportDetailScreen';

export default function ReportDetailRoute() {
  const { id } = useLocalSearchParams<{ id: string }>();

  return <ReportDetailScreen onBack={() => router.back()} reportId={id} />;
}
