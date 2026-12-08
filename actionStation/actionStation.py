'''
Problem Statement: Teaser 3350, 6th Dec 2026

The last 2km into the Penzance Railway Terminus is single track (ST) with a
level crossing (LC) halfway and a 30km/hr speed limit. At 0900, the station’s
four platforms had one train just in and one ready to leave; the minimum
turnaround time is ten minutes. The LC opens for vehicles for exactly 
one minute; it stays closed while a train approaches from either direction on
the ST but may open the instant it passes. Vehicles’ wait times at the crossing
are no more than seven minutes. 
Trains simultaneously on the ST must stay at least 1km apart.

The number of trains that departed Penzance in the following hour, including any 
that departed at precisely 0900 or 1000, was the highest possible, given the 
above conditions.

How many trains was that?
'''

# Assume that the PRT is one point. 
# Assume that after the single track, the point is Point A, where there are 
# unlimited tracks for trains to come and go
# The Level crossing point is LC
# The time train takes from A <--> LC is 2 minutes and LC <--> PRT is 2 minutes
# Rules
# PRT can handle only  four trains at a time. 
# Trains needs to be 1km apart, that is 2 minutes apart. 
# If a train is travelling in one direction, another train cannot enter from opp
# direction as its a single track. 
# LC will close as soon as a train starts a journey and will open as soon as it 
# crosses the journey. So the max number of trains that can travel from one side 
# is 3. Fourth one have the LC closed for 8 minutes which is not acceptable. 

nOfTrainsReadyToLeaveAtPRT = []
nOfTrainsReadyToLeaveAtLC  = 300 # Assume a big number, 
lstTrainDepartureTimes = list(range(0,61))
enumDirectionOfTravel = {"Up", "Down"}

trainTravelItinerary = {TrainNumber, DepartureTime, DirectionOfTravel}


prtStationStatus = []


initialState = [1,1] # number of trains ready to depart from PRT and from terminal A 


currentState = initialState

travelTree = []
foreach minute in lstTrainDepartureTimes:
    if len(travelTree) == 0:
        if currentState[0] == 1: # train can depart from south




