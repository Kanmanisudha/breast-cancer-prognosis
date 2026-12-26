# OncoPrognosis Workbench — Frontend Redesign Audit

## Scope

This report documents the existing frontend and recommends a redesign that keeps current research functionality. It is based on a read-only inspection. No existing project files were changed, and no tests or builds were run.

## 1. Frontend folder structure

```text
frontend/
├── index.html                  # HTML document and React mount element
├── package.json                # Scripts and dependencies
├── package-lock.json
├── vite.config.ts              # Vite config and local /api proxy
├── tsconfig.json
├── tsconfig.app.json
├── tsconfig.node.json
├── Dockerfile
├── nginx.conf                  # Static hosting and /api reverse proxy
├── README.md                   # Vite template documentation
├── public/
│   ├── favicon.svg
│   └── icons.svg
└── src/
    ├── main.tsx                # React entry point; imports index.css
    ├── App.tsx                 # Application shell and tab navigation
    ├── App.css                 # Vite starter styles; not imported by main.tsx
    ├── index.css               # Current custom design system and responsive styles
    ├── api.ts                  # API calls and sample CSV URL
    ├── firebase.ts             # Firebase web client and ID token helper
    ├── types.ts                # API data and form TypeScript types
    ├── assets/
    │   ├── hero.png
    │   ├── react.svg
    │   └── vite.svg
    └── components/
        ├── AssessmentResult.tsx
        ├── AuthModal.tsx
        ├── ClinicalForm.tsx
        ├── ContributionChart.tsx
        ├── HistoryView.tsx
        ├── ModelInfoView.tsx
        └── SurvivalChart.tsx
```

The primary application entry point is `src/main.tsx`, which mounts `App` inside React `StrictMode`. `App.tsx` uses local React state to switch between Assessment, Case History, and Model & Validation. There is no URL routing library or route-based navigation; the screens are conditional views inside the same app shell. Authentication appears in a modal.

## 2. Existing pages and components

| Screen or component | Current purpose |
|---|---|
| Assessment (`App.tsx`) | Main workspace for entering research inputs and running a prediction. It combines the form and result area. |
| Assessment input (`ClinicalForm.tsx`) | Collects a research tag, age, recorded sex, stage, expression source, and save-to-history preference. Offers synthetic example mode and CSV upload mode. |
| Assessment results (`AssessmentResult.tsx`) | Displays 3- and 5-year PFI event risk, PFI-free probability, log relative hazard, warning and quality notes, charts, model provenance, and PDF download. Shows an introductory empty state before a result exists. |
| Probability chart (`SurvivalChart.tsx`) | Interactive SVG curve of estimated PFI-free probability over time, with hover details. |
| Contribution chart (`ContributionChart.tsx`) | Horizontal diverging bars showing factor contributions relative to a reference, along with contribution values and a legend. |
| Case History (`HistoryView.tsx`) | Displays saved assessment summaries in a table, with refresh and delete actions and loading, error, and empty states. |
| Model & Validation (`ModelInfoView.tsx`) | Shows artifact and model details, training counts, exploratory evaluation metrics, limitations, and the required gene panel. |
| Sign-in / demo modal (`AuthModal.tsx`) | Provides Firebase email/password sign-in and account creation when configured, or explains Local Demo Mode otherwise. |

Reusable UI is currently implemented with shared CSS classes in `index.css` rather than a component library. Common patterns include cards, alerts, buttons, inputs, segmented controls, tables, badges, gene chips, and modal styles.

## 3. Frameworks and libraries

- **React 19** and **React DOM** provide the UI and component rendering.
- **TypeScript** defines component props and API data types.
- **Vite** runs the development server and builds the frontend.
- **Custom CSS** in `src/index.css` provides the design system and responsive layouts. There is no Tailwind, Bootstrap, or other CSS framework.
- **lucide-react** provides interface icons.
- **Firebase Web SDK** provides optional client-side email/password authentication.
- **Oxlint** is included as the lint script/tool.
- There is no routing library or third-party component library.

## 4. Existing API integrations

`src/api.ts` uses `VITE_API_BASE_URL` when set and otherwise defaults to `/api/v1`. It obtains an optional Firebase ID token through `firebase.ts` and attaches it as a bearer token for authenticated requests.

| Method | Endpoint | Frontend use |
|---|---|---|
| `GET` | `/health` | Gets app/model version and auth/storage mode for the header and form. |
| `GET` | `/model/metadata` | Loads model metadata, allowed input ranges, gene list, evaluation metrics, and limitations. |
| `GET` | `/examples/synthetic.csv` | Supplies the downloadable example expression CSV. |
| `POST` | `/predict` | Sends clinical fields and synthetic source selection as JSON. |
| `POST` | `/predict/csv` | Sends clinical fields, CSV file, scale confirmation, tag, and save preference as multipart form data. |
| `POST` | `/report/pdf` | Requests a PDF report for the current prediction. |
| `GET` | `/assessments` | Loads saved summaries for the current user/demo store. |
| `DELETE` | `/assessments/{assessment_id}` | Deletes a saved assessment. |

The frontend also integrates with Firebase Auth for auth-state changes, sign-in, account creation, sign-out, and ID token retrieval. Vite proxies `/api` to `http://127.0.0.1:8000` during local development. Nginx proxies `/api/` to the backend service in the container deployment.

Do not change API endpoint paths, HTTP methods, authentication behavior, request field names/formats, or response contracts represented by `src/types.ts` as part of a visual redesign.

## 5. Features that must be preserved

### Assessment input and prediction

- Synthetic example and uploaded CSV modes.
- Sample synthetic CSV download.
- CSV file picker and drag-and-drop upload.
- CSV requirements and normalization-scale confirmation.
- Research tag, age, recorded sex, and stage inputs, including metadata-driven age and stage options.
- Client-side age, file, and scale-confirmation checks, plus server error display and loading state.
- Save-summary preference and the ability to run without saving.
- Existing behavior that raw uploaded CSVs are not retained in assessment history.

### Results and reports

- 3-year and 5-year risk and PFI-free probability figures.
- Interactive probability curve and its hover details.
- Factor-contribution chart, numeric values, reference direction, and explanatory caveat.
- Safety warnings, quality notes, model version, model hash, and saved/not-saved status.
- PDF report generation and download, including download-in-progress and error states.

### History, model transparency, and account behavior

- Assessment history loading, refresh, empty/error display, and deletion.
- Model metadata, training information, exploratory metrics and confidence intervals, limitations, and full required gene panel.
- Firebase sign-in, account creation, sign-out, auth-state handling, and bearer token attachment.
- Local Demo Mode when Firebase is not configured, including its local history behavior.
- The pre-clinical research notice and its statement that the tool is not cleared for diagnosis or treatment decisions.

## 6. Screen-by-screen redesign recommendations

1. **App shell and navigation**
   - Keep the three current destinations and make the active destination easy to identify.
   - Make navigation and account actions clear on small screens.
   - Keep the pre-clinical notice visible and readable without letting it dominate the page.
   - Preserve the model version and Firebase/Local Demo status indicators.

2. **Assessment input**
   - Organize the form into a clear sequence: profile, expression data, and save/run options.
   - Use beginner-friendly labels and short explanations for synthetic data and CSV uploads.
   - Keep technical normalization and gene-panel details close to the upload flow, with advanced details collapsible where practical.
   - Preserve all current controls, validation rules, and upload behaviors.

3. **Assessment results**
   - Give the 3-year and 5-year results a clear first reading order and define PFI terms in plain language.
   - Group the curve, factor explanation, warnings, provenance, and PDF action into a consistent card layout.
   - Retain technical values and caveats while making the purpose of each section easier to understand.

4. **Case History**
   - Improve scanability with clearer headings and a responsive layout for narrow viewports.
   - Preserve all current record fields, timestamps, source badges, refresh behavior, deletion, and loading/error/empty states.

5. **Model & Validation**
   - Split dense material into approachable sections such as model overview, evaluation, limitations, and required genes.
   - Explain terms such as C-index and Brier score in beginner-friendly language while retaining original values and confidence intervals.
   - Keep artifact version/hash, endpoint, training counts, full gene list, and all governance/limitation content available.

6. **Sign-in and demo modal**
   - Simplify explanatory copy and clarify whether the app is in Firebase or Local Demo Mode.
   - Retain sign-in/account creation, validation, errors, and the continue-in-demo action.

7. **Responsive and accessible behavior**
   - Check layouts for mobile and tablet widths, especially the assessment grid, history table, charts, and model metadata.
   - Preserve semantic labels, accessible names, status announcements, visible errors, and keyboard-operable controls.
   - Ensure chart information is available as text as well as through visual interaction.

## 7. Implementation plan

1. Redesign the shared visual foundation in `src/index.css` around a friendly, modern, card-based academic project style, with consistent spacing, type hierarchy, colors, and responsive behavior.
2. Update the app shell and navigation in `App.tsx` while preserving the current tab destinations, auth state, status indicators, and safety notice.
3. Simplify the assessment form presentation in `ClinicalForm.tsx` without changing its input values, validation, source selection, upload handling, or submitted payloads.
4. Restructure the result presentation in `AssessmentResult.tsx`, preserving all metrics, explanations, warnings, provenance, and PDF behavior. Refine chart presentation while retaining the current chart data and interactions in `SurvivalChart.tsx` and `ContributionChart.tsx`.
5. Redesign `HistoryView.tsx` for clearer scanning and responsive use while preserving the record fields and refresh/delete behavior.
6. Reorganize `ModelInfoView.tsx` into clearer sections while retaining the complete metadata, evaluation numbers, caveats, and gene panel.
7. Simplify `AuthModal.tsx` copy and appearance while preserving Firebase and demo-mode behavior.
8. Keep the existing frontend dependencies and backend/deployment contracts unchanged. Do not alter backend files, model code or artifacts, API paths, or request/response formats.

Implementation should begin only after approval. The current audit makes no project changes beyond this report file.
