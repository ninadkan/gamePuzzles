'''

Teaser 3347, Sunday November 15 2026

Croquet League

In our croquet league, everyone plays against everyone else exactly once during
the season. At the end of the season, the top four players, ranked by number 
of wins (draws are not possible), progress to the playoff stage. If players are 
tied on number of wins, then individual game scores are used to determine the ranking. 
The minimum number of wins needed to guarantee progression (irrespective of 
individual game scores) is four times the maximum number of wins with which it is 
impossible to progress (again irrespective of game scores).

How many players are in the league?

'''

# Let the number of players in the league be N
noOfPlayersInLeague = N
# Each player wins  a,b,c,d where sum of all wins is (a+b+c+d+...) = (N-1)(N)/2
# Max time one player can win = N-1
# Min time one player can win = 0
