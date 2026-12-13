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
- Each reminder stores a date, time, and alert preference: Notification or Alarm.
- Notification mode uses the browser Notifications API. Allow notifications when Chrome asks, or enable them from the site settings.
- Alarm mode plays a repeating sound and displays a dismissible alarm overlay while the AutoCare page is open.
- Keep the AutoCare browser tab open and the computer awake for dependable local reminders. If the browser is closed, the computer is asleep, or the page is stopped, this local website cannot guarantee an alert. True background alerts while closed require a hosted push-notification service / installed app and additional setup.
- The first interaction with the page unlocks browser audio; this is a browser security requirement.
