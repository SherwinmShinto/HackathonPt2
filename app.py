from flask import Flask, render_template, redirect, request, flash
from datetime import date
import taskfuncs
import readwrite

app = Flask(__name__)
app.secret_key = "taskware-dev"

def load_all_tasks():
    return taskfuncs.normalize_tasks(readwrite.load_tasks())

@app.route("/")
def home():
    tasks = load_all_tasks()
    all_tasks = taskfuncs.get_tasks(tasks)
    
    pending = [t for t in all_tasks if not t["completed"]]
    completed = [t for t in all_tasks if t["completed"]]

    return render_template("index.html",
                           pending_tasks=pending,
                           completed_tasks=completed)
    
@app.route("/add", methods=["GET", "POST"])
def add():
    if request.method == "POST":
        tasks = load_all_tasks()
        task_id, errors = taskfuncs.add_task(tasks, request.form)
        
        if errors:
            return render_template("task_form.html", task=request.form, errors=errors)
        
        readwrite.update_tasks(tasks)
        flash("Task added")
        return redirect("/")
        
    return render_template("task_form.html")
    
@app.route("/remove/<task_id>", methods=["POST"])
def remove(task_id):
    tasks = load_all_tasks()
    
    if taskfuncs.delete_task(tasks, task_id):
        readwrite.update_tasks(tasks)
        flash("Task removed")
    else:
        flash("Task not found")
    
    return redirect("/")    

@app.route("/complete/<task_id>", methods=["POST"])
def complete(task_id):
    tasks = load_all_tasks()
    
    if taskfuncs.complete_task(tasks, task_id):
        readwrite.update_tasks(tasks)
        flash("Task completed")
    else:
        flash("Task not found")
    
    return redirect(request.referrer or "/")
    
@app.route("/edit/<task_id>", methods=["POST"])
def edit(task_id):
    tasks = load_all_tasks()
    valid, errors = taskfuncs.edit_task(tasks, task_id, request.form)
        
    if valid:
        readwrite.update_tasks(tasks)
        flash("Task updated")
    else:
        for message in errors.values():
            flash(message)
            
    return redirect(request.referrer or "/")
    
@app.route("/note/<task_id>", methods=["POST"])
def add_note(task_id):
    tasks = load_all_tasks()
    valid, errors = taskfuncs.save_note(tasks, task_id, request.form.get("note", ""))
    
    if valid:
        readwrite.update_tasks(tasks)
        flash("Note saved")
    else:
        for message in errors.values():
            flash(message)
    
    return redirect(request.referrer or "/")

@app.route("/calendar", methods=["GET"])
def view_calendar():
    viewed_year = request.args.get("year", type=int)
    viewed_month = request.args.get("month", type=int)
    selected_date = request.args.get("date")
    
    if not (viewed_year and viewed_month) or not (1 <= viewed_month <= 12):
        viewed_year = date.today().year
        viewed_month = date.today().month
        
    tasks = load_all_tasks()
    date_data = taskfuncs.build_month(tasks, viewed_year, viewed_month, selected=selected_date)
    
    return render_template("calendar.html",
                           month=date_data)

@app.context_processor
def inject_side_month():
    tasks = load_all_tasks()
    today = date.today()
    date_data = taskfuncs.build_month(tasks, today.year, today.month)
    
    return {"side_month": date_data}

if __name__ == "__main__":
    app.run(debug=True)