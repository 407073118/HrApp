# Mobile Morning Brief Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Replace the static daily brief snippets with a clickable current-day research timeline and a native mobile reading experience for the A-share pre-market morning report.

**Architecture:** Keep the existing light institutional home composition, but model each daily publication as a typed timeline event. A route-level wrapper navigates from the published morning-report event to a native detail screen; the source HTML is represented as structured mobile data rather than embedded in a WebView.

**Tech Stack:** Expo SDK 54, React Native, Expo Router, TypeScript, Jest, React Native Testing Library

---

### Task 1: Lock the homepage timeline interaction

**Files:**
- Modify: `apps/mobile/__tests__/features/home-screen.test.tsx`
- Modify: `apps/mobile/src/features/home/HomeScreen.tsx`
- Modify: `apps/mobile/app/(tabs)/index.tsx`

**Steps:**
1. Add a failing test for “今日时间线”, the 06:02 published report, its report metrics, pending follow-up nodes, and the open-report callback.
2. Run the focused test and confirm the failure is caused by the old static brief UI.
3. Add the callback boundary and native timeline composition.
4. Re-run the focused test and require a clean pass.

### Task 2: Model the report as structured mobile content

**Files:**
- Create: `apps/mobile/src/types/daily-brief.ts`
- Create: `apps/mobile/src/data/morning-brief.ts`
- Create: `apps/mobile/src/services/daily-briefs.ts`
- Test: `apps/mobile/__tests__/services/daily-briefs.test.ts`

**Steps:**
1. Write failing tests for report lookup and unknown IDs.
2. Define the timeline event, report, decision, scenario, holding, checklist and evidence types.
3. Transcribe the decision-critical content from the provided 2026-08-19 HTML report into typed data.
4. Implement report lookup and verify the focused tests pass.

### Task 3: Build the native mobile report reader

**Files:**
- Create: `apps/mobile/src/features/briefs/DailyBriefDetailScreen.tsx`
- Create: `apps/mobile/app/brief/[id].tsx`
- Modify: `apps/mobile/app/_layout.tsx`
- Test: `apps/mobile/__tests__/features/daily-brief-detail-screen.test.tsx`

**Steps:**
1. Write a failing screen test for the report title, status, decisions, opening checklist, scenarios, holdings and evidence boundary.
2. Implement an action-first native reader: conclusion, four opening checks, scenarios, decision overview, market snapshot, holdings, then evidence.
3. Transform desktop tables into compact mobile rows and keep raw evidence in a low-priority section.
4. Re-run focused and full tests.

### Task 4: Verify the mobile integration

**Steps:**
1. Run `npm test -- --runInBand`.
2. Run `npm run typecheck`.
3. Run `npm run lint`.
4. Run `npx expo export --platform ios --output-dir dist/ios`.
5. Run `npm run prebuild -- --platform ios --no-install` and `npm run ios:pods`.
6. Confirm the Xcode workspace still exposes the `app` scheme.
