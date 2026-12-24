package com.arkadia.mie

import android.content.Intent
import android.os.Bundle
import android.text.InputType
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.Toast
import android.app.Activity
import com.arkadia.mie.core.ProjectStore
import com.arkadia.mie.ui.Palette
import com.arkadia.mie.ui.UiKit
import java.io.File
import java.text.DateFormat
import java.util.Date

/** Project browser: the entry point of the workstation. */
class MainActivity : Activity() {

    private val ui by lazy { UiKit(this) }
    private lateinit var store: ProjectStore
    private lateinit var list: LinearLayout
    private lateinit var emptyHint: android.widget.TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        store = ProjectStore(projectRoot())
        render()
    }

    override fun onResume() {
        super.onResume()
        if (::list.isInitialized) refreshList()
    }

    private fun projectRoot(): File = File(filesDir, "mie-studio/projects")

    private fun render() {
        val (scroll, page) = ui.scrollPage()
        setContentView(scroll)

        page.addView(ui.label("MIE / STUDIO", 12, Palette.ACCENT, true))
        page.addView(ui.space(6))
        page.addView(ui.label("Finish the take\nyou already recorded.", 26, Palette.TEXT, true))
        page.addView(ui.space(6))
        page.addView(ui.body("Local-first workstation: import or record, edit on a timeline, analyse, finish, then export an approved WAV. Audio never leaves this device."))
        page.addView(ui.space(16))

        page.addView(ui.fullWidth(ui.primaryButton("＋ New project") { promptNewProject() }, 50))
        page.addView(ui.space(14))
        page.addView(ui.sectionTitle("Projects"))
        page.addView(ui.space(6))

        list = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        page.addView(list)
        emptyHint = ui.body("No projects yet. Create one to begin.")
        page.addView(emptyHint)
        page.addView(ui.space(18))
        page.addView(ui.label("MIE Studio 0.2.0 · offline · originals are never overwritten", 11, Palette.FAINT))
        refreshList()
    }

    private fun refreshList() {
        list.removeAllViews()
        val projects = store.listProjects()
        emptyHint.visibility = if (projects.isEmpty()) android.view.View.VISIBLE else android.view.View.GONE
        projects.forEach { summary ->
            val card = ui.card()
            card.addView(ui.label(summary.name, 17, Palette.TEXT, true))
            val when_ = DateFormat.getDateTimeInstance(DateFormat.MEDIUM, DateFormat.SHORT).format(Date(summary.updatedAt))
            card.addView(ui.label("${summary.trackCount} track(s) · updated $when_", 11, Palette.MUTED))
            card.addView(ui.space(8))
            val actions = ui.row()
            val open = ui.primaryButton("Open") { openProject(summary.id) }
            actions.addView(open, LinearLayout.LayoutParams(0, ui.dp(44), 1f))
            val rename = ui.secondaryButton("Rename") { promptRename(summary.id, summary.name) }
            actions.addView(rename, LinearLayout.LayoutParams(0, ui.dp(44), 1f).apply { leftMargin = ui.dp(8) })
            val delete = ui.secondaryButton("Delete") { confirmDelete(summary.id, summary.name) }
            actions.addView(delete, LinearLayout.LayoutParams(0, ui.dp(44), 1f).apply { leftMargin = ui.dp(8) })
            card.addView(actions)
            list.addView(card, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply { bottomMargin = ui.dp(10) })
        }
    }

    private fun promptNewProject() {
        val input = EditText(this).apply {
            hint = "Project name"
            inputType = InputType.TYPE_CLASS_TEXT
            setSingleLine()
        }
        android.app.AlertDialog.Builder(this)
            .setTitle("New project")
            .setView(input)
            .setPositiveButton("Create") { _, _ ->
                val project = store.createProject(input.text.toString())
                openProject(project.id)
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun promptRename(id: String, current: String) {
        val input = EditText(this).apply {
            setText(current)
            setSingleLine()
        }
        android.app.AlertDialog.Builder(this)
            .setTitle("Rename project")
            .setView(input)
            .setPositiveButton("Save") { _, _ ->
                store.renameProject(id, input.text.toString())
                refreshList()
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun confirmDelete(id: String, name: String) {
        android.app.AlertDialog.Builder(this)
            .setTitle("Delete project?")
            .setMessage("\"$name\" and its renders will be removed from this device. This cannot be undone.")
            .setPositiveButton("Delete") { _, _ ->
                store.deleteProject(id)
                refreshList()
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun openProject(id: String) {
        val exists = store.loadProject(id) != null
        if (!exists) {
            Toast.makeText(this, "Project could not be opened", Toast.LENGTH_SHORT).show()
            return
        }
        startActivity(Intent(this, StudioActivity::class.java).putExtra(StudioActivity.EXTRA_PROJECT_ID, id))
    }
}
