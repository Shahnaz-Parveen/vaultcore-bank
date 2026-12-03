import json
import random
import string
from pathlib import Path
  


class Bank:
    database = 'data.json'
    data = []

    try:
        if Path(database).exists():
            with open(database) as fs:
                data = json.loads(fs.read())
        else:
            print("no such file exists")
    except Exception as err:
         print(f"as exception occured as {err}") 

    @classmethod
    def __update(cls):
         with open(cls.database,'w') as fs:
              fs.write(json.dumps(Bank.data))

    @classmethod
    def __accountgenerate(cls):
         alpha = random.choices(string.ascii_letters,k=3)
         num = random.choices(string.digits,k=3)
         spchar = random.choices("!@#$%^&*",k=1)
         id = alpha + num + spchar
         random.shuffle(id)
         return "".join(id)


    def createaccount(self):
            info = {
                 "name": input("Tell your name :-"),
                 "age" : int(input("Tell your age :-")),
                 "email": input("Tell your email :-"),
                 "pin" : int(input("Tell your 4 number PIN :-")),
                 "account no." : Bank.__accountgenerate(),
                 "balance" : 0
            }
            if info['age'] < 18 or len(str(info['pin'])) != 4:
                print("sorry you can not create your account")
            else:
                print("account has been created successfully")
                for i in info :
                    print(f"{i} : {info[i]}")
                print("please note down your account number")

                Bank.data.append(info)
                
                Bank.__update()


    def depositmoney(self):
          accnumber = input("Please tell your account number :-")
          pin = int(input("Please tell your 4 number PIN as well :-"))

          userdata = [i for i in Bank.data if i['account no.'] == accnumber and i['pin'] == pin]
          if userdata == []:
               print("sorry your account number or pin is incorrect")
          else:
               amount = int(input("Please tell the amount you want to deposit :-"))
               if amount > 100000 or amount < 0:
                    print("sorry you can not deposit below 100000 or negative amount")
               else:
                    userdata[0]['balance'] += amount
                    Bank.__update()
                    print(f"your account has been credited with {amount} and your current balance is {userdata[0]['balance']}")


    def withdrawmoney(self):
          accnumber = input("Please tell your account number :-")
          pin = int(input("Please tell your 4 number PIN as well :-"))

          userdata = [i for i in Bank.data if i['account no.'] == accnumber and i['pin'] == pin]
          if userdata == []:
               print("sorry your account number or pin is incorrect")
          else:
               amount = int(input("Please tell the amount you want to withdraw :-"))
               if amount > userdata[0]['balance']:
                    print("sorry you do not have sufficient balance")
               else:
                    userdata[0]['balance'] -= amount
                    Bank.__update()
                    print(f"your account has been debited with {amount} and your current balance is {userdata[0]['balance']}")


    def showdetails(self):
         accnumber = input("Please tell your account number :-")
         pin = int(input("Please tell your 4 number PIN as well :-")) 
         userdata = [i for i in Bank.data if i['account no.'] == accnumber and i['pin'] == pin]
         print("your information is as follows :-")
         for i in userdata[0]:
              print(f"{i} : {userdata[0][i]}")


    def updatedetails(self):
         accnumber = input("Please tell your account number:-")
         pin = int(input("Please tell your 4 number PIN as well:-"))
         userdata = [i for i in Bank.data if i['account no.'] == accnumber and i['pin'] == pin]
         if userdata == []:
              print("sorry your account number or pin is incorrect")
         else:
              print("you can not update the age, account number and balance")
              print("Fill the details for change or leave it blank if no chnage is required")
              newdata = {
                   "name": input("Tell your name or press enter to skip:-"),
                   "email": input("Tell your email or press enter to skip:-") ,
                   "pin": int(input("Tell your 4 number PIN or press enter to skip:-"))
              }
              if newdata['name'] == "":
                   newdata['name'] = userdata[0]['name']
              if newdata['email'] == "":
                   newdata['email'] = userdata[0]['email']
              if newdata['pin'] == "":
                   newdata['pin'] = userdata[0]['pin']
              newdata['age'] = userdata[0]['age']
              newdata['account no.'] = userdata[0]['account no.']
              newdata['balance'] = userdata[0]['balance']
              if type(newdata['pin']) == str:
                   newdata['pin']= int(newdata['pin'])
              for i in newdata:
                   if newdata[i] == userdata[0][i]:
                        continue
                   else:
                        userdata[0][i]=newdata[i]
              Bank.__update() 
              print("your details have been updated successfully")

    def deleteaccount(self): 
         accnumber = input("Please tell your account number:-")
         pin = int(input("Please tell your 4 number PIN as well:-"))
         userdata = [i for i in Bank.data if i['account no.'] == accnumber and i['pin'] == pin]
         if userdata == []:
              print("sorry your account number or pin is incorrect")
         else:
              check = input("Are you sure you want to delete your account? (y/n):-")
              if check == 'n' or check == 'N':
                   print("your account has not been deleted")
              else:
                   index = Bank.data.index(userdata[0])
                   Bank.data.pop(index)
                   print("your account has been deleted successfully")
                   Bank.__update
               

user = Bank()
print("press 1 to create an account")
print("press 2 to deposit money in the account")
print("press 3 to withdraw money")
print("press 4 to check balance and details of the account")
print("press 5 to update the details")
print("press 6 to delete your account")

check = int(input("Tell your response :-"))
if check == 1:
     user.createaccount()
if check == 2:
     user.depositmoney()
if check == 3:
     user.withdrawmoney()
if check == 4:
     user.showdetails()
if check == 5:
     user.updatedetails()
if check == 6:
     user.deleteaccount()