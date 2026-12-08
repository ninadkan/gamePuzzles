'''

Sunday November 22 2026
Teaser 3348

Remembering my PIN

With fraud scams on the increase I’m concerned about losing my bank card or 
having it stolen and somebody gaining access to my four-digit PIN. For this 
reason I don’t write my PIN down anywhere, but how can I remember it?

By chance I’ve found that the PIN that I have is a perfect square. Also, I can 
check it before use, as when I divide it by seven of the eight numbers between 
two and nine there is a remainder of one. I can’t reveal my PIN’s last digit 
as you should then be able to work it out.

What is my PIN?

'''
squares = [ x**2 for x in range(32, 100)]
denominators= list(range(2,10))

pinNumber = []
for sq_value in squares:
    remainderCount = 0
    for divisor in denominators:
        if (sq_value % divisor) == 1:
            remainderCount += 1

    if remainderCount == 7: # numnber of divisions are 
        pinNumber.append(sq_value)
 
print("Total number of solutions possible = {}, solutions = {}".format(str(len(pinNumber)), pinNumber))
print("As three have the last digits as '1', the PIN has a unique value ")
print("and cannot have the last digit as '1'; PIN = 3035")
