from flask import Flask, render_template, redirect, request, flash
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
    
    return redirect("/")

if __name__ == "__main__":
    app.run(debug=True)