import { Routes } from '@angular/router';
import { HomeComponent } from './pages/home/home.component';
import { LoginComponent } from './pages/login/login.component';
import { InventoryComponent } from './pages/inventory/inventory.component';
import { StudentsComponent } from './pages/students/students.component';
import { EventsComponent } from './pages/events/events.component';
import { FeesComponent } from './pages/fees/fees.component';
import { MusicComponent } from './pages/music/music.component';
import { AnnouncementsComponent } from './pages/announcements/announcements.component';
import { ImportExportComponent } from './pages/import-export/import-export.component';
import { TeamComponent } from './pages/team/team.component';
import { authGuard } from './core/auth.guard';

export const routes: Routes = [
  { path: '', component: HomeComponent, title: 'Caesura Core' },
  { path: 'login', component: LoginComponent, title: 'Sign in — Caesura Core' },
  { path: 'inventory', component: InventoryComponent, title: 'Inventory — Caesura Core', canActivate: [authGuard] },
  { path: 'students', component: StudentsComponent, title: 'Students & Ensembles — Caesura Core', canActivate: [authGuard] },
  { path: 'events', component: EventsComponent, title: 'Events & Attendance \u2014 Caesura Core', canActivate: [authGuard] },
  { path: 'fees', component: FeesComponent, title: 'Fees \u2014 Caesura Core', canActivate: [authGuard] },
  { path: 'music', component: MusicComponent, title: 'Music Library \u2014 Caesura Core', canActivate: [authGuard] },
  { path: 'announcements', component: AnnouncementsComponent, title: 'Announcements \u2014 Caesura Core', canActivate: [authGuard] },
  { path: 'import-export', component: ImportExportComponent, title: 'Import / Export \u2014 Caesura Core', canActivate: [authGuard] },
  { path: 'team', component: TeamComponent, title: 'Team \u2014 Caesura Core', canActivate: [authGuard] },
  { path: '**', redirectTo: '' },
];
