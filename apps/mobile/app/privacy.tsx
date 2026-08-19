import { router } from 'expo-router';

import { PrivacyPolicyScreen } from '@/src/features/legal/PrivacyPolicyScreen';

export default function PrivacyPolicyRoute() {
  return <PrivacyPolicyScreen onBack={() => router.back()} />;
}
