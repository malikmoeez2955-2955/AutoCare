AUTOCARE — FINAL MULTI-VEHICLE MANAGEMENT WEBSITE

FEATURES
- Sign up / sign in with hashed passwords and session login.
- Successful sign-in opens the private dashboard automatically.
- Separate user accounts; each user sees only their own records.
- Add and remove Cars, Bikes, Rickshaws and Trucks.
- Vehicle specifications: model year, engine capacity, horsepower, transmission, fuel type and fuel economy.
- Maintenance history with cost, date and notes.
- Expenses with categories including Fuel, Parts, Insurance, Registration, Parking, Toll, Cleaning and Other.
- The old separate Fuel Tracker page/menu is removed. Fuel spending is entered in Expenses by selecting category Fuel.
- Reminders can be marked completed/reopened and deleted.
- Compare 2 or 3 vehicles side-by-side: specs, fuel expenses, maintenance costs and other expenses.
- Comparison uses real saved data. Missing costs are shown as No data, not assumed to be zero.
- Responsive dark interface, vehicle imagery and smooth transitions.

RUN ON WINDOWS
1. Extract the ZIP.
2. Open the AutoCare_Complete folder.
3. Double-click START_AUTOCARE.bat.
4. Keep the black terminal window open while using the site.
5. Browser opens http://127.0.0.1:5050 . If not, paste that address in Chrome.

Manual run (inside this folder):
  py -m pip install -r requirements.txt
  py app.py

DATABASE
A fresh autocare.db is created in this project folder. It does not use your previous corrupted project database. Back up this folder's autocare.db before reinstalling or moving the project.

IMAGES / INTERNET
Vehicle and workshop images are loaded from Unsplash and need internet access. Core records, login, comparison and database functions run locally.

IMPORTANT
This is a local development website on your computer, not a public internet-hosted website. Public deployment requires hosting, HTTPS and production configuration. Change AUTOCARE_SECRET before public deployment.


REMINDER ALERTS — IMPORTANT
- In Reminders, press “Enable notifications + test sound” once and allow Chrome notifications. This click also unlocks audio playback.
- When a reminder becomes due, AutoCare always shows an in-page alarm overlay. If sound was unlocked, Alarm mode repeats the sound; the overlay includes a manual Play alarm sound fallback.
- Browser/OS notifications can still be blocked by site permissions, Windows Focus Assist/Do Not Disturb, or browser settings.
- Keep the AutoCare tab open and the computer awake. This local website cannot alert after the browser is closed or the computer is asleep. Background push alerts require a hosted HTTPS service worker and push subscription setup.
- The alert deduplication key was versioned in this release so reminders previously marked as alerted by older broken builds can fire again.
- The first interaction with the page unlocks browser audio; this is a browser security requirement.
