# Private Fund Mobile Workspace Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a polished first version of an internal private-fund research app that runs on iPhone and Android with home briefs, AI Chat, report discovery, report details, and a security profile.

**Architecture:** Use an Expo Router mobile client under `apps/mobile`, with route files kept thin and reusable product logic in `src`. Local typed fixtures and asynchronous service boundaries make the prototype immediately runnable while preserving a clean path to company APIs.

**Tech Stack:** Expo SDK 54, React Native, Expo Router, TypeScript, Jest, React Native Testing Library

---

### Task 1: Scaffold the cross-platform client

**Files:**
- Create: `apps/mobile/package.json`
- Create: `apps/mobile/app.json`
- Create: `apps/mobile/app/_layout.tsx`
- Create: `apps/mobile/app/(tabs)/_layout.tsx`
- Create: `apps/mobile/tsconfig.json`

**Step 1:** Run `npx create-expo-app@latest apps/mobile --template default@sdk-54 --no-agents-md`.

**Step 2:** Run `npx expo install --dev jest-expo @testing-library/react-native @types/jest react-test-renderer` from `apps/mobile`.

**Step 3:** Configure `test`, `typecheck`, and lint scripts plus Jest setup.

**Step 4:** Run the unmodified template checks to establish a clean generated baseline.

### Task 2: Define theme and typed research data

**Files:**
- Create: `apps/mobile/src/theme/tokens.ts`
- Create: `apps/mobile/src/types/research.ts`
- Create: `apps/mobile/src/data/mock-data.ts`
- Test: `apps/mobile/__tests__/services/reports.test.ts`
- Create: `apps/mobile/src/services/reports.ts`

**Step 1: Write the failing test**

Test that report search matches title, author, sector and tags, category filtering narrows results, and unknown IDs return `undefined`.

**Step 2: Run test to verify it fails**

Run: `npm test -- --runInBand __tests__/services/reports.test.ts`

Expected: FAIL because `src/services/reports` does not exist.

**Step 3: Write minimal implementation**

Add typed fixtures and `filterReports` / `getReportById` functions.

**Step 4: Run test to verify it passes**

Run the same command and expect all report service tests to pass.

### Task 3: Build the shared application shell

**Files:**
- Create: `apps/mobile/src/components/AppScreen.tsx`
- Create: `apps/mobile/src/components/SectionHeader.tsx`
- Create: `apps/mobile/src/components/BrandMark.tsx`
- Modify: `apps/mobile/app/_layout.tsx`
- Modify: `apps/mobile/app/(tabs)/_layout.tsx`
- Test: `apps/mobile/__tests__/components/brand-mark.test.tsx`

**Step 1: Write the failing test**

Render the brand mark and assert the product name and descriptor are accessible.

**Step 2: Run test to verify it fails**

Expected: FAIL because the shared components do not exist.

**Step 3: Write minimal implementation**

Implement safe-area layout, restrained brand treatment and four-tab navigation.

**Step 4: Run tests and expect PASS.**

### Task 4: Implement the daily home workspace

**Files:**
- Replace: `apps/mobile/app/(tabs)/index.tsx`
- Create: `apps/mobile/src/features/home/HomeScreen.tsx`
- Test: `apps/mobile/__tests__/features/home-screen.test.tsx`

**Step 1: Write the failing test**

Assert that the date, daily brief heading, market pulse and recent report title render.

**Step 2:** Verify the test fails because `HomeScreen` is missing.

**Step 3:** Implement the dense, card-light home screen with typed local data.

**Step 4:** Re-run the focused test and full suite.

### Task 5: Implement AI Chat interaction

**Files:**
- Create: `apps/mobile/src/services/chat.ts`
- Create: `apps/mobile/src/features/chat/ChatScreen.tsx`
- Create: `apps/mobile/app/(tabs)/chat.tsx`
- Test: `apps/mobile/__tests__/services/chat.test.ts`
- Test: `apps/mobile/__tests__/features/chat-screen.test.tsx`

**Step 1: Write failing tests**

Assert empty input is rejected, known research questions return an answer with citations, and sending a valid message adds both user and assistant messages.

**Step 2:** Run the focused tests and confirm expected missing-module failures.

**Step 3:** Implement the minimal async Chat service and screen interaction.

**Step 4:** Re-run focused and full tests until green.

### Task 6: Implement report discovery and detail

**Files:**
- Create: `apps/mobile/src/features/reports/ReportsScreen.tsx`
- Create: `apps/mobile/src/features/reports/ReportDetailScreen.tsx`
- Create: `apps/mobile/app/(tabs)/reports.tsx`
- Create: `apps/mobile/app/report/[id].tsx`
- Test: `apps/mobile/__tests__/features/reports-screen.test.tsx`

**Step 1: Write the failing test**

Assert search narrows the list and a category filter updates the visible reports.

**Step 2:** Verify RED.

**Step 3:** Implement report list, search, filters and typed detail view.

**Step 4:** Verify GREEN and run the full suite.

### Task 7: Implement profile and harden the prototype

**Files:**
- Create: `apps/mobile/src/features/profile/ProfileScreen.tsx`
- Create: `apps/mobile/app/(tabs)/profile.tsx`
- Modify: `apps/mobile/app.json`
- Modify: `apps/mobile/README.md`
- Test: `apps/mobile/__tests__/features/profile-screen.test.tsx`

**Step 1:** Write a failing test for employee identity, permission level and security status.

**Step 2:** Verify RED, implement the profile, then verify GREEN.

**Step 3:** Set product metadata, identifiers, portrait orientation and platform appearance.

**Step 4:** Document local run commands, backend seams and security limitations.

### Task 8: Verify completion

**Step 1:** Run `npm test -- --runInBand` and require zero failures.

**Step 2:** Run `npm run typecheck` and require exit code 0.

**Step 3:** Run `npm run lint` and require exit code 0.

**Step 4:** Run `npx expo config --type public` and require valid iOS/Android config.

**Step 5:** Start the Expo development server in non-interactive mode and verify Metro produces a bundle. Record the missing native-toolchain limitation if Xcode or Android SDK remains unavailable.
