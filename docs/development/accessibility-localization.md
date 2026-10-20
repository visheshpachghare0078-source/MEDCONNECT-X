# Accessibility and locale support

## Secure startup pilot scope

The current pilot UI is English-only and supports English (United States) and
English (India) locale conventions. Flutter obtains Material date/time formats
from the platform locale; the administrator web app uses the browser's
`Intl` locale for dates and times. The interface does not claim translation into
other languages. Add a language only after a qualified reviewer checks all
patient-facing and clinical workflow strings, including error and empty states.

## Accessibility provisions

- The web app uses native links, buttons, labels, headings, and navigation;
  status and error updates use live/status or alert semantics.
- Keyboard focus is visible, and the admin dashboard has a skip link to its main
  content. Navigation actions are ordinary buttons with current-page state.
- Reduced-motion preferences disable nonessential CSS animation and Flutter
  loading animation.
- Mobile controls use Material semantics, tooltips for icon-only actions, live
  regions for changing request status, and layout tests at narrow width and 1.8x
  text scaling.
- Text contrast was raised for hints, metadata, and navigation labels; buttons
  retain platform minimum touch targets.

## Pilot verification and scope limits

- The administrator integration test signs in through the MFA form, moves focus
  to the skip link with the keyboard, activates it, and completes a privacy
  request review using accessible role/name queries.
- Flutter widget tests check the privacy request screen at 1.8x text scaling on
  a 320-pixel viewport, verify the request status is exposed as one semantic
  announcement, and confirm English (India) date formatting.
- These checks cover the secure startup pilot's English-language and core
  privacy flows. They do not claim formal WCAG certification or replace a
  qualified assistive-technology review before expanding to additional
  languages or a wider patient rollout.

## Recheck commands

From `mobile/`, run `flutter analyze` and `flutter test`. From `admin/`, run
`npm test` and `npm run build`. Repeat keyboard and assistive-technology review
when a new screen or interactive component is added.
