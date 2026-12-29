import numpy as np
import math
from itertools import product
import pandas as pd

def unique(list1):
    #imput a list
    # return a list containing the unique values of the input
    list_set = set(list1)
    unique_list = list(list_set)
    return unique_list


def generate_words(n, adv=False):
    #Generates all possible codewords and adversary words of length n
    #Excludes all 0 from both, all 1's from codewords due to support constraints
    
    words = [int(np.binary_repr(z)) for z in range(2**n)]
    
    if not adv:
        words.pop(2**n-1)
        
    words.pop(0)

    return words


#takes a list of binary strings (or ints or floats) and converts entries to integers
integer_list = lambda list_binary : [int(ii) for ii in list_binary]




def zero_pad(n, integer): 
    #pads integers with zeros so they look like the same block length
    #return is a string 
    if (len(str(integer)) == n):
        return str(integer) 
    else: 
        zeros = n-len(str(integer))
        return zeros*'0'+str(integer)

#zero pad all the integers in an iterable (list, set, tuple, etc.). Return is a list.
zero_pad_iter = lambda n, my_iter: [zero_pad(n, integer) for integer in my_iter]


#generate all sums given a codebook pair
def generate_sums(cb1, cb2, n):
    #convert the entries of the codebooks to integers
    cb1, cb2 = integer_list(cb1), integer_list(cb2)
    
    #generate all adversary words of length n
    adv = generate_words(n, adv=True)
    
    #possible triples of codeword 1, codeword 2, and adversary word
    triples = list(product(cb1, cb2, adv))
    
    #find the possible (non) adversarial sums
    initial_sums = [sum(Q[:2]) for Q in triples]
    adversarial_sums = [sum(Q) for Q in triples]
    coords = [Q[:2] for Q in triples]
    return initial_sums, adversarial_sums, coords


#given a codebook pair and adversarial options, check whether the codebook is good for partial correction
def good_pair_check(cb1, cb2, n):
    #cb1, cb2 are lists of binary words of binary length n
    #binary codewords in list can be input as strings to allow leading 0's
    
    initial_sums, adversarial_sums, coords = generate_sums(cb1, cb2, n)
    
    #create sets from the sums lists so that we can take intersections
    initial_sums_set = set(initial_sums)
    print(f'non-adversarial sums = {zero_pad_iter(n, initial_sums_set)}')
    adversarial_sums_set = set(adversarial_sums)
    
    #check if there is a sum pair appearing twice the no-adversary set
    check_non_adv_repeat = (len(initial_sums_set) != len(cb1)*len(cb2))
    #check if non-adversarial and adversarial sums have intersection
    check_adv_non_adv_intersect = (len(initial_sums_set.intersection(adversarial_sums_set)) != 0)
    
    #if either bad case occurs, print the issue, then return False
    if check_non_adv_repeat or check_adv_non_adv_intersect:
        if check_non_adv_repeat:
            print(f'False: non-adversarial sums are not unique. |{zero_pad_iter(n, initial_sums_set)}| != {len(cb1)*len(cb2)}')
        if check_adv_non_adv_intersect:
            print(f'False: non-adversarial intersection with adversarial is {zero_pad_iter(n, initial_sums_set.intersection(adversarial_sums_set))}')
        return False
    
    #otherwise, we check whether one codeword can always be recovered in the adversarial setting
    else:
        
        unique_adversarial_sums = unique(adversarial_sums)

        # Check that repeated outputs all match on at least one of the two users
        for index in range(len(unique_adversarial_sums)):
            
            #for each unique adversarial sum, collect all user 1 and user 2 codewords that contribute to create that sum
            adv_sum = unique_adversarial_sums[index]
            user_1 = [coords[k][0] for k in range(len(adversarial_sums)) if adversarial_sums[k] == adv_sum]
            user_2 = [coords[k][1] for k in range(len(adversarial_sums)) if adversarial_sums[k] == adv_sum]
            
            unique_user_1 = unique(user_1)
            unique_user_2 = unique(user_2)
                                                  
            # if both users have multiple codewords that could result in that sum, we can't decode either user
            if (len(unique_user_1) > 1) and (len(unique_user_2) > 1):
                print(f'False: possible codewords from codebook 1 resulting in {zero_pad(n, adv_sum)} are {zero_pad_iter(n, unique_user_1)}')
                print(f'possible codewords from codebook 2 resulting in {zero_pad(n, adv_sum)} are {zero_pad_iter(n, unique_user_2)}')
                return False
        return True                      