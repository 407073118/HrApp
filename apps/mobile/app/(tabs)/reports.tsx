import { router } from 'expo-router';

import { ReportsScreen } from '@/src/features/reports/ReportsScreen';

export default function ReportsRoute() {
  return <ReportsScreen onOpenReport={(reportId) => router.push(`/report/${reportId}`)} />;
}
