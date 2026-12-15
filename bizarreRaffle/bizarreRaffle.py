'''

Teaser 3351

Sunday December 13 2026, 12.01am, The Sunday Times

Bizarre Raffle

One afternoon, George, Martha and Clark were selling raffle tickets at the 
church bazaar. Each of them started with a book of 200 tickets and sold tickets
in batches. Each batch comprised a perfect square number of tickets, but not 
all batches contained the same number of tickets. After anybody sold a batch 
they had a prime number of tickets left in their book, and they kept selling 
batches of square numbers of tickets until it was no longer possible to leave 
a prime number remaining (1 does not count as a prime number). 

At the end of the afternoon, George had sold more tickets than Martha, 
and Clark had sold more tickets than George.

How many tickets in total were sold?

'''
def getPrimeNumbers(lower, upper):
    primeNumber = []
    for num in range(lower, upper + 1):
        for i in range(2, num):
            if (num % i) == 0: # not a prime
                break
        else: # what is this else? 
            primeNumber.append(num)
    return primeNumber

import bisect
class TopN:
    """Keeps the N largest numbers seen so far, in ascending order."""
    def __init__(self, n=3):
        self.n = n
        self.items = []          # always sorted ascending

    def add(self, value):
        if value not in self.items: # include only unique values
            if len(self.items) < self.n:
                bisect.insort(self.items, value)      # still filling up
            elif value > self.items[0]:               # bigger than the smallest kept
                self.items.pop(0)                     # drop the smallest
                bisect.insort(self.items, value)      # slot new value in place
        return self.items

class Node:
    def __init__(self, v, remainingNumber, parentNumber):
        self.children = []
        self.number = v
        self.parentNumber = parentNumber
        self.remainingNumber = remainingNumber
        self.currentTicketSold = startingNumberOfTickets - remainingNumber # maintains current count

def populateChildren(node):
    for squareNumbers in squares:
        remNo = node.remainingNumber - squareNumbers
        if remNo in primes :
            childNode = Node(squareNumbers, remNo, node.number)
            node.children.append(childNode) 
            populateChildren(childNode) #recurse
    return

def iterateTree(node):
    bleafNode = False
    if len(node.children) == 0: # end node
        bleafNode = True
        t.add(node.currentTicketSold)  # maintains a list of top 3 
    #print("Parent Number = {}, Square batch = {}, sold ticket = {}, leaf Node = {}".\
    #        format(node.parentNumber, node.number, node.currentTicketSold, bleafNode))
    for childNode in node.children:
          iterateTree(childNode)

startingNumberOfTickets = 200
squares = [x**2 for x in range(2,15)] # 15*15 = 225
primes  = getPrimeNumbers(2,200)
root = Node(0, 200, 0)
populateChildren(root)
t = TopN(3)
iterateTree(root)
topThree = t.add(0)
print("Tickets sold by Martha = {}, George = {}, Clark = {}".format(topThree[0], topThree[1], topThree[2]))
print("Solution to the puzzle is {}".format(sum(topThree)))




