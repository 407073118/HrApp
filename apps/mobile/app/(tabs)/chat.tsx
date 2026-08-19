import { useLocalSearchParams } from 'expo-router';

import { ChatScreen } from '@/src/features/chat/ChatScreen';

export default function ChatRoute() {
  const { context } = useLocalSearchParams<{ context?: string | string[] }>();
  const activeContext = Array.isArray(context) ? context[0] : context;

  return <ChatScreen context={activeContext} />;
}
