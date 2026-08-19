import { router } from 'expo-router';

import { ProfileScreen } from '@/src/features/profile/ProfileScreen';

export default function ProfileRoute() {
  return <ProfileScreen onOpenPrivacy={() => router.push('/privacy')} />;
}
