def bad(x, lst=[]):
    try:
        for i in range(len(lst)):
            if x:
                if x > 0:
                    if x > 5:
                        lst.append(i)
    except:
        pass
    unused = 99
    return lst
