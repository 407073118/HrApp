import { router } from 'expo-router';

import { HomeScreen } from '@/src/features/home/HomeScreen';

export default function HomeRoute() {
  return (
    <HomeScreen
      onAskMainFocus={(context) =>
        router.push({
          pathname: '/chat',
          params: {
            context,
            prompt: context,
            source: 'home-main-focus',
          },
        })
      }
      onOpenBrief={(reportId) => router.push(`/brief/${reportId}`)}
      onOpenReport={(reportId) => router.push(`/report/${reportId}`)}
    />
  );
}
