# Firebase Setup (5-minute guide)

The app runs out of the box in **Local Demo Mode** (local JSON history, no sign-in required). Follow these steps to switch to live **Firebase Authentication + Cloud Firestore**.

## 1. Create a Firebase Project
1. Go to [Firebase Console](https://console.firebase.google.com/) and create a project (e.g., `oncoprognosis-preclinical`).
2. **Authentication → Sign-in method:** Enable **Email/Password**.
3. **Firestore Database:** Create a database in **Production mode** (choose a region close to you, e.g., `asia-south1` Mumbai for India).

## 2. Deploy Security Rules & Composite Index
From this folder (with Firebase CLI installed):
```bash
firebase deploy --only firestore:rules,firestore:indexes
```
Or copy `firestore.rules` directly into **Firestore → Rules** and create the composite index on `assessments` (`owner_uid` ASC, `created_at` DESC).

These rules ensure:
- Users can only read/delete **their own** non-PHI assessment records.
- Creates/updates go exclusively through the FastAPI backend (`firebase-admin`).
- Raw gene expression CSVs are **never** stored in Firestore.

## 3. Configure Frontend (`frontend` / `.env`)
1. **Project settings → General → Your apps → Web app (`</>`)**
2. Copy the config values into `.env`:
```env
VITE_FIREBASE_API_KEY=...
VITE_FIREBASE_AUTH_DOMAIN=...
VITE_FIREBASE_PROJECT_ID=...
VITE_FIREBASE_APP_ID=...
```

## 4. Configure Backend (`backend` / `.env`)
1. **Project settings → Service accounts → Generate new private key**
2. Save the downloaded JSON outside git (e.g., `./secrets/firebase-admin.json`).
3. Update `.env`:
```env
ALLOW_DEMO_MODE=false
FIREBASE_PROJECT_ID=your-project-id
FIREBASE_SERVICE_ACCOUNT_PATH=/absolute/path/to/firebase-admin.json
```
4. Restart the backend (or rebuild with `docker compose up --build`). The header badge will switch from **Local Demo** to **Firebase**.

## Important Notice
Before storing any real patient identifiers or using outputs for clinical care, you must complete independent clinical validation, DPDP Act 2023 / HIPAA / GDPR compliance review, ethics/IRB approval, and applicable SaMD regulatory clearance (e.g., CDSCO / FDA / CE-MDR).
