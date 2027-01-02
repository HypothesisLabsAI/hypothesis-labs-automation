# Privacy Policy — Hypothesis Labs Uploader

**Last updated:** January 2, 2027

This privacy policy applies solely to **Hypothesis Labs Uploader**, a private, single-owner automation script hosted in this repository (`HypothesisLabsAI/hypothesis-labs-automation`) that publishes speculative science and engineering YouTube Shorts to the owner's own YouTube channel.

## 1. No Public User Data Collection
- This tool is **not** offered as a public app or service and does **not** have public sign-ins, user accounts, cookies, analytics trackers, or advertisements.
- It does **not** collect, store, process, sell, or share personal information from YouTube viewers, website visitors, or third parties.

## 2. Google / YouTube API Data Accessed
- The tool requests only the minimum OAuth 2.0 scope required to publish videos:
  - `https://www.googleapis.com/auth/youtube.upload`
- This permission is used solely by the repository owner's automated workflow to upload generated video files and their associated metadata (title, description, tags, and synthetic-media disclosure flag) to the owner's authorized channel.
- It does **not** read, modify, or export channel comments, subscriber lists, Gmail, Drive, Contacts, or other Google account data.

## 3. Credential Storage & Security
- OAuth credentials (`YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, and `YOUTUBE_REFRESH_TOKEN`) are stored exclusively in encrypted GitHub Actions repository secrets and are never committed to source control.
- Access can be revoked by the account owner at any time from Google Account permissions: https://myaccount.google.com/permissions.

## 4. Limited Use Disclosure
The tool's use and transfer of information received from Google APIs adheres to the [Google API Services User Data Policy](https://developers.google.com/terms/api-services-user-data-policy), including the Limited Use requirements.

## 5. Contact
For questions about this repository or policy, please open an issue at https://github.com/HypothesisLabsAI/hypothesis-labs-automation/issues.
