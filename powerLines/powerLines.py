'''
Teaser 3349
Sunday November 29 2026

Power Lines

An American railroad built a terminal where two narrow-gauge mining tracks 
curved away from the junction of north-south and east-west highways. 
Track A reaches a point one mile east and one mile north of the junction; 
a north-south pipeline ran under this point. 
I knew the area enclosed by the east-west highway (from the junction), 
the pipeline and track A would be 1/(N+1) square miles, where N is a two-digit
whole number. 
Track B goes between the same two points and is further northwest, 
but is symmetrical with track A about the SW-NE line.

The land enclosed by the two tracks covered a whole number of acres 
(640 acres = 1 square mile), curiously a multiple of each of its digits.

What is that area?

'''

# Integration of area x to the power of n is (x**p(n+1))/(n+1), for the path
# passing through origin and 1 mile it translates to 1/(n+1)
# For the inverted curve, its n/(n+1)
# Therefore the area covered by the two curves is 
# The equation is (N-1)/(N+1) = P/640, P is a whole number
# N is a two digit whole number
# N = 10a + b
# and the answer (P) should be divisible by 'its digits'

digits = []

# recursive formula. Global variable is populated
# ensure that the digits array is cleared before calling 
# this function. 

def get_digit(num):
    global digits 
    if num < 10:
        digits.append(int(num))
    else:
        digits.append(int(num % 10))
        get_digit(num // 10)
    return


def resolveProblem():
    global digits
    for N in range(10, 100): # N is in two digit whole number
        P = (N-1)*640/(N+1)
        if P.is_integer() :
            digits = []
            get_digit(P)
            # now if the digits contain 0, then we cannot check, so ignore
            if 0 not in digits:
                for nums in digits:
                    if (P % nums) != 0: 
                        break
                else: # I still don't get this else, 
                    print("Solution found = {}, Area = {}".format(N, P))
                
resolveProblem()
