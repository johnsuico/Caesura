import { Routes } from '@angular/router';
import { HomeComponent } from './pages/home/home.component';
import { LoginComponent } from './pages/login/login.component';
import { InventoryComponent } from './pages/inventory/inventory.component';
import { authGuard } from './core/auth.guard';

export const routes: Routes = [
  { path: '', component: HomeComponent, title: 'Caesura' },
  { path: 'login', component: LoginComponent, title: 'Sign in — Caesura' },
  { path: 'inventory', component: InventoryComponent, title: 'Inventory — Caesura', canActivate: [authGuard] },
  { path: '**', redirectTo: '' },
];
