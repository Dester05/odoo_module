#  -*- coding: utf-8 -*-

'''
Created on 20 Oct. 2017

@author: DESTER
'''



from datetime import time, date, timedelta
import time, datetime
from dateutil import parser


#fonction qui retourne un nombre sur au moins deux caracteres sous chaine
def str2charNumber(nb):
    if (len(str(nb)) == 1):
        return '0'+str(nb)
    else:
        return str(nb)



#Retourne vrai si l'année passé en paramètre est bissextile
def bissextile(annee):
    annee = int(annee)
    bissextile = False
    if annee % 400 == 0:
        bissextile = True
    elif annee % 100 == 0:
        bissextile = False
    elif annee % 4 == 0:
        bissextile = True
    else :
        bissextile = False
    return bissextile

 # retourne la date en lettre en francais d'une date au format AAAA-MM-JJ
def getNameDate(dat):
    mois = ['Jan','Fév','Mars','Avril','Mai','Juin','Juil','Août','Sept','Oct','Nov','Déc']
    #mois = ['Janvier','Février','Mars','Avril','Mai','Juin','Juillet','Août','Septembre','Octobre','Novembre','Décembre']
    m = mois[parser.parse(dat).month-1]
    d = parser.parse(dat).day
    y = parser.parse(dat).year #strftime("%A")
    if d == 1:
        dd = '1er'
    else:
        dd = str(d)
    return dd+" "+m+" "+str(y)

#fonction qui retourne les jours du mois passé
def get_list_day_last_month():
    mois = date.today().month - 1
    annee = date.today().year
    if mois <= 0:
        mois = 12
        annee = annee - 1
    diff = 0
    if (mois == 2):
        diff=28
        if bissextile(annee):
            diff = 29
    else:
        if (mois==1 or mois == 3 or mois == 5 or mois == 7 or mois == 8 or mois == 10 or mois == 12):
            diff = 31
        else:
            diff = 30

    list_day = []
    i=1
    fin=30
    if (mois == 2):
        fin = 28
        if bissextile(annee):
            fin = 29
    else:
        if (mois==1 or mois == 3 or mois == 5 or mois == 7 or mois == 8 or mois == 10 or mois == 12):
            fin=31
        else:
            fin = 30

    while i <= fin:
        j = str2charNumber(annee)+'-'+str2charNumber(mois)+'-'+str2charNumber(i)
        list_day.append(j)
        i=i+1
    return list_day

#fonction qui retourne les jours du mois en cours
def get_list_day_month_():
    jr = date.today().day
    mois = date.today().month
    annee = date.today().year
    list_day = get_list_day_last_month()
    i=1
    fin=30
    if (mois == 2):
        fin = 28
        if bissextile(annee):
            fin = 29
    else:
        if (mois==1 or mois == 3 or mois == 5 or mois == 7 or mois == 8 or mois == 10 or mois == 12):
            fin=31
        else:
            fin = 30

    while i <= fin:
        j = str2charNumber(annee)+'-'+str2charNumber(mois)+'-'+str2charNumber(i)
        list_day.append(j)
        i=i+1
    return list_day


def get_list_day_month():
    nb_day = 120
    date_today = parser.parse(date.today().strftime('%Y-%m-%d'))
    date_begin = date_today - datetime.timedelta(days=nb_day)
    list = []
    while date_begin <= date_today:
        jour = date_begin.strftime('%Y-%m-%d')
        list.append(jour)
        date_begin = date_begin + datetime.timedelta(days=1)
    return list

def get_list_day_month(date_deb, date_fin):
    nb_day = 120
    date_today = parser.parse(date.today().strftime('%Y-%m-%d'))
    # d2 = parser.parse(date_fin)
    # d1 = parser.parse(date_deb)
    # r = relativedelta.relativedelta(d2, d1)

    date_begin = parser.parse(date_deb)
    date_fin = parser.parse(date_fin)
    list = []
    while date_begin <= date_fin:
        jour = date_begin.strftime('%Y-%m-%d')
        list.append(jour)
        date_begin = date_begin + datetime.timedelta(days=1)
    return list


#Affiche un chiffre avec separateur de milier
def separateur_millier( n, sep = "."):
    s = str(int(n))
    l = len(s)
    d = l / 3
    for i in range(1,d+1):
        s = s[:l-3*i] + sep + s[l-3*i:]
    return s

#Affiche un chiffre avec separateur de milier avec retour du vide si chiffre egale à zero
def separateur_millier_with_vide( n, sep = "."):
    if n == 0:
        return ""
    s = str(int(n))
    l = len(s)
    d = l / 3
    for i in range(1,d+1):
        s = s[:l-3*i] + sep + s[l-3*i:]
    return s
