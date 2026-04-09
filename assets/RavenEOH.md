Context: We have a “raven api” which uses an LLM to generate chemical retrosynthesis steps, this tool is intended to take in take in user input, Send to the Raven API with prompt engineering (i.e. give structured input for \_\_ molecule retrosynthesis as JSON { steps: \[  
{  
step: 1,   
mols: \[  
{name: hydrogen, num: 2},   
  	 {name: oxygen, num: 2}  
\]  
},  
{  
step: 2,   
mol: \[   
{  
{name: hydrogen, num: 2},   
   		{name: oxygen, num: 2}  
}  
\]  
				}  
			}

Takes the structured molecules and visualizes using pymol or even just something that can generate orbs and send it to front end to visualize them. There may be ways to do this in ts that I'm unaware of.

Python REST or c++ backend, TS frontend

the api is currently callable to us through an ssh connection in terminal and then running a specific python file with a command that i dont have memorized right now

could you make the code use environment variables or something similar to plug in the ssh info and commands being run to keep them confidential \- this ssh is in the form \_\_\_@\_\_\_\_.ncsa.illinois.edu, and then a password

I have also created a figma mock up to base the ui around.

It should be plug and play, so the app still runs if the api is not working properly, but it just lets the user know that there's some type of error with the api.