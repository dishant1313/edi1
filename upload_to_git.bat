@echo off
git add .
git commit -m "Upload project to edi1 repo"
git branch -M main
git remote remove origin 2>nul
git remote add origin https://github.com/dishant1313/edi1.git
git push -u origin main
echo Done!
