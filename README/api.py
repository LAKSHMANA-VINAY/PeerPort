import http.client
import json

# API Request Setup
conn = http.client.HTTPSConnection("irctc-indian-railway-pnr-status.p.rapidapi.com")

headers = {
    'x-rapidapi-key': "4f46823c82mshc414203004bd536p14d485jsnc3bea3133452",
    'x-rapidapi-host': "irctc-indian-railway-pnr-status.p.rapidapi.com"
}

conn.request("GET", "/getPNRStatus/4321689531", headers=headers)

res = conn.getresponse()
data = res.read()

# Parse JSON response
response = json.loads(data.decode("utf-8"))

# Check for success
if response.get("success") and "data" in response:
    info = response["data"]

    # Extract basic info
    train_name = info.get("trainName")
    train_number = info.get("trainNumber")
    arrival_date = info.get("arrivalDate")
    ticket_fare = info.get("ticketFare")
    date_of_journey = info.get("dateOfJourney")
    reservation_upto = info.get("reservationUpto")
    boarding_point = info.get("boardingPoint")

    # Extract passenger info (assuming first passenger)
    passenger = info.get("passengerList", [{}])[0]
    current_status = passenger.get("currentStatus")
    seat_no = passenger.get("currentBerthNo")
    coach = passenger.get("currentCoachId") or "Not Allotted"

    # Print the required details
    print("🚆 Train Name:", train_name)
    print("🔢 Train Number:", train_number)
    print("🗓️ Date of Journey:", date_of_journey)
    print("🛬 Arrival Date:", arrival_date)
    print("📍 Boarding Point:", boarding_point)
    print("🎯 Reservation Upto:", reservation_upto)
    print("💺 Current Status:", current_status)
    print("🪑 Seat Number:", seat_no)
    print("🚪 Coach:", coach)
    print("💰 Ticket Fare: ₹", ticket_fare)

else:
    print("❌ Failed to fetch PNR status. Please check the API key or PNR number.")
