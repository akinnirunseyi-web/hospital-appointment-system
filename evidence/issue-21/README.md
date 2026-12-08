\# Issue #21 Acceptance Test Results



Tested build `8711f71` in Docker Compose and Minikube.



\## Docker Compose



\- Passed patient registration, retrieval, and update.

\- Passed appointment booking, slot removal, and SNS email delivery.

\- Verified duplicate booking returned HTTP 409.

\- Verified cancellation released the slot.

\- Verified invalid input returned HTTP 400 and nonexistent patients returned HTTP 404.

\- Verified booking returned HTTP 503 during a Patient Service outage, created no appointment, and recovered after the service restarted.

\- Verified an SNS failure left the appointment confirmed and recorded the notification as failed.



\## Minikube



\- Registered a synthetic patient and booked Dr. Maya Chen for December 9, 2026, at 9:00 a.m. Eastern.

\- Verified the booked slot disappeared and the SNS email matched the booking confirmation.



\## Evidence



\- \[Minikube booking confirmation](minikube-booking-confirmation.webp)

\- \[Matching SNS email](minikube-sns-email.webp)

