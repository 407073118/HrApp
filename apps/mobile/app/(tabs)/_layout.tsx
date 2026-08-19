import { Ionicons } from '@expo/vector-icons';
import { Tabs } from 'expo-router';
import type { ComponentProps } from 'react';

import { palette } from '@/src/theme/tokens';

type IconName = ComponentProps<typeof Ionicons>['name'];

const tabIcons: Record<string, { active: IconName; inactive: IconName }> = {
  index: { active: 'pulse', inactive: 'pulse-outline' },
  chat: { active: 'chatbubble-ellipses', inactive: 'chatbubble-ellipses-outline' },
  reports: { active: 'document-text', inactive: 'document-text-outline' },
  profile: { active: 'person-circle', inactive: 'person-circle-outline' },
};

export default function TabLayout() {
  return (
    <Tabs
      screenOptions={({ route }) => ({
        headerShown: false,
        sceneStyle: { backgroundColor: palette.ink },
        tabBarActiveTintColor: palette.gold,
        tabBarInactiveTintColor: palette.muted,
        tabBarHideOnKeyboard: true,
        tabBarIcon: ({ color, focused, size }) => {
          const icons = tabIcons[route.name] ?? tabIcons.index;
          return <Ionicons color={color} name={focused ? icons.active : icons.inactive} size={size} />;
        },
        tabBarLabelStyle: {
          fontSize: 10,
          fontWeight: '600',
          marginTop: 1,
        },
        tabBarStyle: {
          backgroundColor: palette.inkElevated,
          borderTopColor: palette.line,
          borderTopWidth: 1,
          height: 76,
          paddingBottom: 9,
          paddingTop: 8,
        },
      })}>
      <Tabs.Screen
        name="index"
        options={{
          title: '首页',
        }}
      />
      <Tabs.Screen
        name="chat"
        options={{
          title: 'Chat',
        }}
      />
      <Tabs.Screen
        name="reports"
        options={{
          title: '研报',
        }}
      />
      <Tabs.Screen
        name="profile"
        options={{
          title: '关于',
        }}
      />
    </Tabs>
  );
}
